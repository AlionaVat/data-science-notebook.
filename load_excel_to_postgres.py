#!/usr/bin/env python3
"""
Load a finalized SUISA Excel export into PostgreSQL (no intermediate CSV).

Example:
python load_excel_to_postgres.py --replace \
  --excel "output/exports/suisa_FINAL_mb_mbplus_discogs.xlsx" \
  --conn "postgresql+psycopg2://localhost:5432/suisa" \
  --table "suisa_tracks" \
  --expected-composers 4110
"""

from __future__ import annotations

import argparse
import re
import sys
from pathlib import Path
from typing import Dict, List, Tuple

try:
    import pandas as pd
except ModuleNotFoundError:
    pd = None  # type: ignore[assignment]

try:
    from sqlalchemy import create_engine, text
    from sqlalchemy.engine import Engine
    from sqlalchemy.types import Text
except ModuleNotFoundError:
    create_engine = None  # type: ignore[assignment]
    text = None  # type: ignore[assignment]
    Engine = object  # type: ignore[assignment,misc]
    Text = None  # type: ignore[assignment]

TOKENS_UNKNOWN = {"", "unknown", "nan", "<na>", "none", "-", "n/a", "na", "?"}
IDENTIFIER_RE = re.compile(r"^[A-Za-z_][A-Za-z0-9_]*$")


def fail(message: str, exit_code: int = 1) -> None:
    print(f"ERROR: {message}", file=sys.stderr)
    raise SystemExit(exit_code)


def parse_args() -> argparse.Namespace:
    def parse_sheet(value: str) -> int | str:
        if re.fullmatch(r"-?\d+", value):
            return int(value)
        return value

    parser = argparse.ArgumentParser(description="Load SUISA Excel into PostgreSQL")
    parser.add_argument(
        "--excel",
        default="output/exports/suisa_FINAL_mb_mbplus_discogs.xlsx",
        help="Path to Excel file",
    )
    parser.add_argument(
        "--conn",
        default="postgresql+psycopg2://localhost:5432/suisa",
        help="SQLAlchemy connection string",
    )
    parser.add_argument("--table", default="suisa_tracks", help="Target table name")
    parser.add_argument(
        "--schema",
        default=None,
        help="Optional target schema (for example: public)",
    )
    parser.add_argument(
        "--sheet",
        type=parse_sheet,
        default=0,
        help="Excel sheet name or index (default: first sheet)",
    )
    parser.add_argument(
        "--chunksize",
        type=int,
        default=2000,
        help="Insert chunk size for pandas.to_sql (default: 2000)",
    )
    parser.add_argument(
        "--replace",
        action="store_true",
        help="Replace target table (DROP/CREATE)",
    )
    parser.add_argument(
        "--keep-unknown-tokens",
        action="store_true",
        help="Keep unknown Komponist tokens as text instead of converting to NULL",
    )
    parser.add_argument(
        "--expected-composers",
        type=int,
        default=None,
        help="Optional expected number of valid Komponist values (for example: 4110)",
    )
    parser.add_argument(
        "--strict-expected",
        action="store_true",
        help="Exit with error if --expected-composers does not match DB result",
    )
    return parser.parse_args()


def ensure_dependencies() -> None:
    missing = []
    if pd is None:
        missing.append("pandas")
    if create_engine is None or text is None or Text is None:
        missing.append("sqlalchemy")

    if missing:
        fail(
            "Missing required Python packages: "
            f"{', '.join(missing)}. Install with: "
            "'pip install pandas sqlalchemy openpyxl psycopg2-binary'"
        )


def validate_identifier(name: str, label: str) -> None:
    if not IDENTIFIER_RE.match(name):
        fail(
            f"Invalid {label} '{name}'. Use only letters, digits, and underscores, "
            "and do not start with a digit."
        )


def normalize_columns(df: pd.DataFrame) -> pd.DataFrame:
    cleaned_columns = [str(col).strip() for col in df.columns]
    duplicates = sorted({col for col in cleaned_columns if cleaned_columns.count(col) > 1})
    if duplicates:
        fail(f"Duplicate column names after trimming whitespace: {duplicates}")
    df = df.copy()
    df.columns = cleaned_columns
    return df


def find_komponist_column(df: pd.DataFrame) -> str:
    for col in df.columns:
        if col.casefold() == "komponist":
            return col
    fail(
        "Column 'Komponist' not found in Excel. Available columns: "
        f"{', '.join(df.columns.astype(str).tolist())}"
    )


def komponist_masks(series: pd.Series) -> Tuple[pd.Series, pd.Series]:
    komponist = series.astype("string")
    komponist_trimmed = komponist.fillna("").str.strip()
    komponist_norm = komponist_trimmed.str.lower()
    is_unknown = komponist_norm.isin(TOKENS_UNKNOWN)
    return komponist_trimmed, is_unknown


def stats_from_unknown_mask(is_unknown: pd.Series) -> Dict[str, int]:
    unknown = int(is_unknown.sum())
    total = int(len(is_unknown))
    valid = total - unknown
    return {"total": total, "valid_komponist": valid, "empty_or_unknown": unknown}


def coerce_to_text_frame(df: pd.DataFrame) -> pd.DataFrame:
    out = df.copy()
    for col in out.columns:
        as_string = out[col].astype("string")
        out[col] = as_string.where(as_string.notna(), None)
    return out


def quote_identifier(engine: Engine, identifier: str) -> str:
    return engine.dialect.identifier_preparer.quote(identifier)


def quote_qualified_table(engine: Engine, table: str, schema: str | None) -> str:
    table_sql = quote_identifier(engine, table)
    if schema:
        return f"{quote_identifier(engine, schema)}.{table_sql}"
    return table_sql


def build_db_check_sql(
    quoted_table: str,
    quoted_komponist_column: str,
    unknown_tokens: List[str],
) -> Tuple[str, Dict[str, str]]:
    params = {f"tok_{idx}": token for idx, token in enumerate(unknown_tokens)}
    predicate = f"{quoted_komponist_column} IS NULL OR TRIM({quoted_komponist_column}) = ''"
    if params:
        placeholders = ", ".join(f":{name}" for name in params.keys())
        predicate = f"{predicate} OR LOWER(TRIM({quoted_komponist_column})) IN ({placeholders})"

    sql = f"""
        SELECT
            COUNT(*) AS total,
            SUM(CASE WHEN {predicate} THEN 1 ELSE 0 END) AS empty_or_unknown,
            SUM(CASE WHEN NOT ({predicate}) THEN 1 ELSE 0 END) AS valid_komponist
        FROM {quoted_table}
    """
    return sql, params


def main() -> None:
    args = parse_args()
    ensure_dependencies()

    xlsx = Path(args.excel)
    if not xlsx.exists():
        fail(f"Excel file not found: {xlsx}")
    if args.chunksize <= 0:
        fail("--chunksize must be a positive integer")

    validate_identifier(args.table, "table name")
    if args.schema:
        validate_identifier(args.schema, "schema name")

    print(f"Reading Excel: {xlsx}")
    try:
        df = pd.read_excel(xlsx, sheet_name=args.sheet)
    except ImportError as exc:
        fail(
            "Excel reader dependency is missing. Install with: "
            "'pip install openpyxl'"
        )
    except ValueError as exc:
        fail(f"Unable to read sheet '{args.sheet}' from {xlsx}: {exc}")

    df = normalize_columns(df)
    komponist_col = find_komponist_column(df)

    komponist_trimmed, is_unknown = komponist_masks(df[komponist_col])
    source_stats = stats_from_unknown_mask(is_unknown)
    print(f"Rows in Excel: {source_stats['total']}")
    print(f"Valid Komponist in Excel: {source_stats['valid_komponist']}")
    print(f"Empty/unknown in Excel: {source_stats['empty_or_unknown']}")

    if not args.keep_unknown_tokens:
        df[komponist_col] = komponist_trimmed.mask(is_unknown, pd.NA)
        print("Komponist normalization: unknown tokens converted to NULL before loading.")
    else:
        df[komponist_col] = komponist_trimmed
        print("Komponist normalization: unknown tokens kept as text.")

    load_df = coerce_to_text_frame(df)

    mode = "replace" if args.replace else "append"
    print(
        "Loading into PostgreSQL:",
        f"conn={args.conn}",
        f"schema={args.schema or '(default)'}",
        f"table={args.table}",
        f"mode={mode}",
    )
    engine = create_engine(args.conn)

    dtype_map = {column: Text() for column in load_df.columns}
    load_df.to_sql(
        args.table,
        engine,
        schema=args.schema,
        if_exists=mode,
        index=False,
        dtype=dtype_map,
        method="multi",
        chunksize=args.chunksize,
    )

    non_empty_unknown_tokens = sorted(token for token in TOKENS_UNKNOWN if token)
    quoted_table = quote_qualified_table(engine, args.table, args.schema)
    quoted_komponist = quote_identifier(engine, komponist_col)
    db_check_sql, db_check_params = build_db_check_sql(
        quoted_table=quoted_table,
        quoted_komponist_column=quoted_komponist,
        unknown_tokens=non_empty_unknown_tokens,
    )

    with engine.begin() as conn:
        row = conn.execute(text(db_check_sql), db_check_params).mappings().first()

    if row is None:
        fail("DB verification query returned no rows")

    db_stats = {
        "total": int(row["total"]),
        "empty_or_unknown": int(row["empty_or_unknown"] or 0),
        "valid_komponist": int(row["valid_komponist"] or 0),
    }
    print("DB check:", db_stats)

    if args.replace:
        if db_stats["total"] != source_stats["total"]:
            print(
                "WARNING: Row count mismatch after replace load:",
                f"excel={source_stats['total']}",
                f"db={db_stats['total']}",
            )
        if db_stats["valid_komponist"] != source_stats["valid_komponist"]:
            print(
                "WARNING: Valid Komponist mismatch after replace load:",
                f"excel={source_stats['valid_komponist']}",
                f"db={db_stats['valid_komponist']}",
            )

    if args.expected_composers is not None:
        if db_stats["valid_komponist"] == args.expected_composers:
            print(f"Expected composer count matched: {args.expected_composers}")
        else:
            msg = (
                "Expected composer count mismatch: "
                f"expected={args.expected_composers}, got={db_stats['valid_komponist']}"
            )
            if args.strict_expected:
                fail(msg, exit_code=2)
            print(f"WARNING: {msg}")

    print("Done.")


if __name__ == "__main__":
    main()
