# Will an open-weight model fit?

Estimates memory for weights, KV cache and headroom, compares the total with a budget, and shows rounding error from quantising a short list of numbers.

All model shapes and weights are invented. Results are estimates, not measurements. GB means 10^9 bytes and GiB means 2^30 bytes.

## Run

Python 3, standard library only. No network or key.

```
python3 open_model_fit.py
python3 -m unittest -v test_open_model_fit
```

## Limits

- The 20% headroom is an assumption. Measure the real runtime.
- The cache formula is for a plain full KV cache. Other attention or cache designs change it.
- Weight size is parameters x bits / 8. Real files and loaded models differ.
- Quantising the toy list shows rounding error only, not effect on answer quality.
