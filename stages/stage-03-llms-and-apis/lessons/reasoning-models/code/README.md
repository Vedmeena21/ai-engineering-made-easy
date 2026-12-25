# Reasoning model demo (SIMULATED)

Every response and number comes from a local fake model and says nothing about real models.
Python 3, stdlib only, offline, no API key.

    python3 reasoning_demo.py
    python3 -m unittest -v test_reasoning_demo

It shows:

1. Two made-up response shapes normalised to one record.
2. Retry of empty or partial answers, with a ceiling and the cost of every attempt.
3. Picking the cheapest effort level that meets a bar, with cut-off answers counted as fails.
4. How often small and large eval sets pick a level that is truly below the bar.

Built in by design: the token needs, prices, true pass rates, and that every task is equally
hard and independent. The picker is not given the true rates; only the scorer in part 4 reads
them. That a larger set errs less is expected from sampling; how often each size errs here
depends on the invented rates and bar. `run_output.txt` holds the output of one run.
