## What changed

-

## How it was checked

- [ ] `ruff check .` and `ruff format --check .`
- [ ] `pytest -q`
- [ ] Examples, if the change touches the CLI, data loading, or a detector

## Notes

- [ ] No market data, real CSVs, third-party indicator scripts, trading results, or personal strategy rules are added
- [ ] Detector or backtest behavior is unchanged, or a test states the new bar-by-bar behavior and when the signal is known
