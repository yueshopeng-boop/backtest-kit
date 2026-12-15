# Contributing

Thanks for looking at backtest-kit. The project is a small library for look-ahead-free bar research. It is not a trading system, and it does not ship market data.

## Ground rules

- Do not add market data, brokerage exports, real CSVs, third-party indicator scripts, account logs, or trading-result writeups. Examples stay on the synthetic generator.
- Do not add personal strategy rules. Parameters in the examples are illustrations of the API.
- Detector and backtest behavior lives in `backtest_kit/`. Change it only with a test that states the intended bar-by-bar behavior, including when a signal becomes known.
- A formatting-only change should not alter numerical results. `pytest -q` and `python examples/05_lookahead_checks.py` are the check.

## Setup

Python 3.10 or newer.

```bash
python -m venv .venv && source .venv/bin/activate
pip install -e ".[dev]"
```

## Checks

```bash
ruff check .
ruff format --check .
pytest -q
python examples/make_synthetic_data.py
python examples/01_fvg_ifvg.py
python examples/02_crt_smt.py
python examples/03_orb.py
python examples/04_session_volatility.py
python examples/05_lookahead_checks.py
```

`examples/make_synthetic_data.py` rewrites `examples/data/sample_format.csv`. That file in git is a short format sample; do not commit a regenerated copy unless the format itself changed. Other CSVs under `examples/data/` are gitignored.

The README figures are regenerated with matplotlib (not a package dependency):

```bash
pip install matplotlib
python docs/make_figures.py
```

## Pull requests

Open a pull request against `main`. Describe what changed and how you checked it. See the pull-request template.

Report security issues privately. See [SECURITY.md](SECURITY.md). Community behavior is covered by [CODE_OF_CONDUCT.md](CODE_OF_CONDUCT.md).
