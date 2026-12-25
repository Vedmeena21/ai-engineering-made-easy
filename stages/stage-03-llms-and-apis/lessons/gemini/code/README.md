# Gemini call handling (simulated)

`gemini_sim.py` imitates the `generateContent` service with scripted, made-up replies.
It needs Python 3 only: no packages, no network, no API key. It has not been checked
against the live service.

Run from this folder:

```
python3 gemini_sim.py
python3 gemini_sim.py > demo_output.txt
python3 -m unittest -v
```
