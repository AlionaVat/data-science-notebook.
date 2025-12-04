```python
# -----------------------------------------
# Basic Data Science Example in Whatsonx notebook
# Author: Aliona Vataman
# Project: Data Science Notebook
# -----------------------------------------

# Import libraries
import pandas as pd
import numpy as np
import matplotlib.pyplot as plt

# Create a small sample dataset
data = {
    "City": ["Berlin", "Paris", "London", "Rome", "Madrid"],
    "Temperature": [5,10,7,12,15],
    "Rainfall": [30, 45, 25, 50, 20]
}

df = pd.DataFrame(data)

#Show the dataset
print("Sample Dataset:")
print(df)

#Basic statistics
print("/nBasic Statistics:")
print(df.describe())

#Simple calculation: Correlation
correlation = df["Temperature"].corr(df["Rainfall"])
print(f"/nCorrelation between Temperature and Rainfall: {correlation:.2f}")

#Vizualization
plt.figure(figsize=(7,4))
plt.plot(df["City"], df["Temperature"], marker='0')
plt.title("Temperature by City")
plt.xlabel("City")
plt.xlabel("Temperature (°C)")
plt.grig(True)
plt.show()

```

    Sample Dataset:
         City  Temperature  Rainfall
    0  Berlin            5        30
    1   Paris           10        45
    2  London            7        25
    3    Rome           12        50
    4  Madrid           15        20
    /nBasic Statistics:
           Temperature   Rainfall
    count     5.000000   5.000000
    mean      9.800000  34.000000
    std       3.962323  12.942179
    min       5.000000  20.000000
    25%       7.000000  25.000000
    50%      10.000000  30.000000
    75%      12.000000  45.000000
    max      15.000000  50.000000
    /nCorrelation between Temperature and Rainfall: 0.04



    ---------------------------------------------------------------------------

    ValueError                                Traceback (most recent call last)

    File /opt/conda/envs/Python-RT24.1/lib/python3.11/site-packages/matplotlib/markers.py:335, in MarkerStyle._set_marker(self, marker)
        334 try:
    --> 335     Path(marker)
        336     self._marker_function = self._set_vertices


    File /opt/conda/envs/Python-RT24.1/lib/python3.11/site-packages/matplotlib/path.py:130, in Path.__init__(self, vertices, codes, _interpolation_steps, closed, readonly)
        129 vertices = _to_unmasked_float_array(vertices)
    --> 130 _api.check_shape((None, 2), vertices=vertices)
        132 if codes is not None:


    File /opt/conda/envs/Python-RT24.1/lib/python3.11/site-packages/matplotlib/_api/__init__.py:161, in check_shape(shape, **kwargs)
        159     text_shape += ","
    --> 161 raise ValueError(
        162     f"{k!r} must be {len(shape)}D with shape ({text_shape}), "
        163     f"but your input has shape {v.shape}"
        164 )


    ValueError: 'vertices' must be 2D with shape (N, 2), but your input has shape ()

    
    The above exception was the direct cause of the following exception:


    ValueError                                Traceback (most recent call last)

    Cell In[5], line 35
         33 #Vizualization
         34 plt.figure(figsize=(7,4))
    ---> 35 plt.plot(df["City"], df["Temperature"], marker='0')
         36 plt.title("Temperature by City")
         37 plt.xlabel("City")


    File /opt/conda/envs/Python-RT24.1/lib/python3.11/site-packages/matplotlib/pyplot.py:3578, in plot(scalex, scaley, data, *args, **kwargs)
       3570 @_copy_docstring_and_deprecators(Axes.plot)
       3571 def plot(
       3572     *args: float | ArrayLike | str,
       (...)
       3576     **kwargs,
       3577 ) -> list[Line2D]:
    -> 3578     return gca().plot(
       3579         *args,
       3580         scalex=scalex,
       3581         scaley=scaley,
       3582         **({"data": data} if data is not None else {}),
       3583         **kwargs,
       3584     )


    File /opt/conda/envs/Python-RT24.1/lib/python3.11/site-packages/matplotlib/axes/_axes.py:1721, in Axes.plot(self, scalex, scaley, data, *args, **kwargs)
       1478 """
       1479 Plot y versus x as lines and/or markers.
       1480 
       (...)
       1718 (``'green'``) or hex strings (``'#008000'``).
       1719 """
       1720 kwargs = cbook.normalize_kwargs(kwargs, mlines.Line2D)
    -> 1721 lines = [*self._get_lines(self, *args, data=data, **kwargs)]
       1722 for line in lines:
       1723     self.add_line(line)


    File /opt/conda/envs/Python-RT24.1/lib/python3.11/site-packages/matplotlib/axes/_base.py:303, in _process_plot_var_args.__call__(self, axes, data, *args, **kwargs)
        301     this += args[0],
        302     args = args[1:]
    --> 303 yield from self._plot_args(
        304     axes, this, kwargs, ambiguous_fmt_datakey=ambiguous_fmt_datakey)


    File /opt/conda/envs/Python-RT24.1/lib/python3.11/site-packages/matplotlib/axes/_base.py:539, in _process_plot_var_args._plot_args(self, axes, tup, kwargs, return_kwargs, ambiguous_fmt_datakey)
        537     return list(result)
        538 else:
    --> 539     return [l[0] for l in result]


    File /opt/conda/envs/Python-RT24.1/lib/python3.11/site-packages/matplotlib/axes/_base.py:539, in <listcomp>(.0)
        537     return list(result)
        538 else:
    --> 539     return [l[0] for l in result]


    File /opt/conda/envs/Python-RT24.1/lib/python3.11/site-packages/matplotlib/axes/_base.py:532, in <genexpr>(.0)
        529 else:
        530     labels = [label] * n_datasets
    --> 532 result = (make_artist(axes, x[:, j % ncx], y[:, j % ncy], kw,
        533                       {**kwargs, 'label': label})
        534           for j, label in enumerate(labels))
        536 if return_kwargs:
        537     return list(result)


    File /opt/conda/envs/Python-RT24.1/lib/python3.11/site-packages/matplotlib/axes/_base.py:346, in _process_plot_var_args._makeline(self, axes, x, y, kw, kwargs)
        344 default_dict = self._getdefaults(set(), kw)
        345 self._setdefaults(default_dict, kw)
    --> 346 seg = mlines.Line2D(x, y, **kw)
        347 return seg, kw


    File /opt/conda/envs/Python-RT24.1/lib/python3.11/site-packages/matplotlib/lines.py:380, in Line2D.__init__(self, xdata, ydata, linewidth, linestyle, color, gapcolor, marker, markersize, markeredgewidth, markeredgecolor, markerfacecolor, markerfacecoloralt, fillstyle, antialiased, dash_capstyle, solid_capstyle, dash_joinstyle, solid_joinstyle, pickradius, drawstyle, markevery, **kwargs)
        378     marker = 'none'  # Default.
        379 if not isinstance(marker, MarkerStyle):
    --> 380     self._marker = MarkerStyle(marker, fillstyle)
        381 else:
        382     self._marker = marker


    File /opt/conda/envs/Python-RT24.1/lib/python3.11/site-packages/matplotlib/markers.py:255, in MarkerStyle.__init__(self, marker, fillstyle, transform, capstyle, joinstyle)
        253 self._user_joinstyle = JoinStyle(joinstyle) if joinstyle is not None else None
        254 self._set_fillstyle(fillstyle)
    --> 255 self._set_marker(marker)


    File /opt/conda/envs/Python-RT24.1/lib/python3.11/site-packages/matplotlib/markers.py:338, in MarkerStyle._set_marker(self, marker)
        336         self._marker_function = self._set_vertices
        337     except ValueError as err:
    --> 338         raise ValueError(
        339             f'Unrecognized marker style {marker!r}') from err
        341 if not isinstance(marker, MarkerStyle):
        342     self._marker = marker


    ValueError: Unrecognized marker style '0'



    
![png](output_0_2.png)
    



```python

```
