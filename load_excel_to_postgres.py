#!/usr/bin/env python3
"""
Load a SUISA Excel export directly into PostgreSQL.

Example:
  python load_excel_to_postgres.py --replace \
    --excel "output/exports/suisa_FINAL_mb_mbplus_discogs.xlsx" \
    --conn "postgresql+psycopg2://user:pass@localhost:5432/suisa" \
    --schema public \
    --table suisa_tracks
"""

from __future__ import annotations

import argparse
import os
import re
from pathlib import Path
from typing import NoReturn

import pandas as pd
from sqlalchemy import create_engine, text
from sqlalchemy.engine import Engine
from sqlalchemy.types import Text

# Tokens interpreted as "unknown composer" (case-insensitive after stripping).
DEFAULT_TOKENS_UNKNOWN = {
    "",
    "unknown",
    "nan",
    "<na>",
    "none",
    "-",
    "n/a",
    "na",
    "null",
}

VALID_IDENTIFIER_RE = re.compile(r"^[A-Za-z_][A-Za-z0-9_]*$")


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description="Load Excel into PostgreSQL without intermediate CSV."
    )
    parser.add_argument(
        "--excel",
        default="output/exports/suisa_FINAL_mb_mbplus_discogs.xlsx",
        help="Path to Excel file.",
    )
    parser.add_argument(
        "--conn",
        default=os.getenv("DATABASE_URL", ""),
        help=(
            "SQLAlchemy connection string. "
            "If omitted, DATABASE_URL environment variable is used."
        ),
    )
    parser.add_argument(
        "--sheet",
        default=0,
        help='Excel sheet name or index (default: 0, the first sheet).',
    )
    parser.add_argument(
        "--schema",
        default=None,
        help="PostgreSQL schema name (optional).",
    )
    parser.add_argument(
        "--table",
        default="suisa_tracks",
        help="Target table name.",
    )
    parser.add_argument(
        "--replace",
        action="store_true",
        help="Replace table (DROP/CREATE). Default is append.",
    )
    parser.add_argument(
        "--keep-unknown-text",
        action="store_true",
        help=(
            "Keep unknown composer tokens as text instead of converting them to NULL."
        ),
    )
    parser.add_argument(
        "--chunksize",
        type=int,
        default=2000,
        help="Batch size for inserts (default: 2000).",
    )
    return parser.parse_args()


def fail(message: str, exit_code: int = 1) -> NoReturn:
    print(f"ERROR: {message}")
    raise SystemExit(exit_code)


def validate_identifier(name: str, label: str) -> str:
    if not name:
        fail(f"{label} is empty.")
    if not VALID_IDENTIFIER_RE.match(name):
        fail(
            f"Invalid {label} '{name}'. Use letters/numbers/underscore, "
            "starting with a letter or underscore."
        )
    return name


def normalize_komponist(
    df: pd.DataFrame, tokens_unknown: set[str], keep_unknown_text: bool
) -> tuple[pd.DataFrame, int, int]:
    if "Komponist" not in df.columns:
        fail(
            "Column 'Komponist' not found in Excel. "
            f"Available columns: {df.columns.tolist()}"
        )

    # Use pandas string dtype so .str methods are safe with mixed input.
    k = df["Komponist"].astype("string").fillna("").str.strip()
    k_norm = k.str.lower()
    is_unknown = k_norm.isin(tokens_unknown)

    # Count valid composer values.
    filled = int((~is_unknown & (k != "")).sum())
    unknown_or_empty = int((is_unknown | (k == "")).sum())

    if not keep_unknown_text:
        # Preserve non-empty, non-unknown values and set others to NULL.
        df["Komponist"] = k.where(~is_unknown & (k != ""), other=pd.NA)
    else:
        df["Komponist"] = k

    return df, filled, unknown_or_empty


def read_excel(path: Path, sheet: str | int) -> pd.DataFrame:
    if not path.exists():
        fail(f"Excel not found: {path}")
    try:
        return pd.read_excel(path, sheet_name=sheet)
    except Exception as exc:  # pragma: no cover - runtime protection
        fail(f"Failed to read Excel '{path}': {exc}")


def build_dtype_map(df: pd.DataFrame) -> dict[str, Text]:
    # Force all columns to TEXT for schema stability and to avoid dtype conflicts.
    return {column: Text() for column in df.columns}


def run_db_check(
    engine: Engine, schema: str | None, table: str, tokens_unknown: set[str]
) -> dict[str, int]:
    schema_part = f'"{schema}".' if schema else ""
    unknown_list_sql = ", ".join(
        "'" + token.replace("'", "''") + "'" for token in sorted(tokens_unknown)
    )
    query = text(
        f"""
        SELECT
          COUNT(*)::bigint AS total,
          SUM(
            CASE
              WHEN "Komponist" IS NULL
                OR btrim("Komponist") = ''
                OR lower(btrim("Komponist")) IN ({unknown_list_sql})
              THEN 1 ELSE 0
            END
          )::bigint AS unknown_or_empty,
          SUM(
            CASE
              WHEN "Komponist" IS NOT NULL
                AND btrim("Komponist") <> ''
                AND lower(btrim("Komponist")) NOT IN ({unknown_list_sql})
              THEN 1 ELSE 0
            END
          )::bigint AS filled
        FROM {schema_part}"{table}";
        """
    )
    with engine.begin() as conn:
        row = conn.execute(query).mappings().first()
    return {
        "total": int(row["total"]),
        "unknown_or_empty": int(row["unknown_or_empty"]),
        "filled": int(row["filled"]),
    }


def main() -> None:
    args = parse_args()

    if not args.conn:
        fail(
            "No connection string supplied. Use --conn or set DATABASE_URL."
        )
    if args.chunksize <= 0:
        fail("--chunksize must be greater than 0.")

    table = validate_identifier(args.table, "table name")
    schema = validate_identifier(args.schema, "schema name") if args.schema else None

    sheet: str | int
    # argparse returns string; convert integer-like input for index support.
    if isinstance(args.sheet, str) and args.sheet.isdigit():
        sheet = int(args.sheet)
    else:
        sheet = args.sheet

    tokens_unknown = set(DEFAULT_TOKENS_UNKNOWN)

    xlsx = Path(args.excel)
    print(f"Reading Excel: {xlsx}")
    df = read_excel(xlsx, sheet)

    df, filled_local, unknown_local = normalize_komponist(
        df=df,
        tokens_unknown=tokens_unknown,
        keep_unknown_text=args.keep_unknown_text,
    )

    print(f"Rows in file: {len(df)}")
    print(f"Valid Komponist values: {filled_local}")
    print(f"Unknown/empty Komponist values: {unknown_local}")

    print(f"Loading to PostgreSQL table: {schema + '.' if schema else ''}{table}")
    engine = create_engine(args.conn)

    try:
        df.to_sql(
            name=table,
            con=engine,
            schema=schema,
            if_exists="replace" if args.replace else "append",
            index=False,
            dtype=build_dtype_map(df),
            method="multi",
            chunksize=args.chunksize,
        )
        db_stats = run_db_check(engine, schema=schema, table=table, tokens_unknown=tokens_unknown)
        print(f"DB check: {db_stats}")
    except Exception as exc:  # pragma: no cover - runtime protection
        fail(f"Database load failed: {exc}")
    finally:
        engine.dispose()

    print("Done.")


if __name__ == "__main__":
    main()
