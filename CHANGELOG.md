# Changelog

All notable changes to this project are documented in this file. The format is based on [Keep a Changelog](https://keepachangelog.com/en/1.1.0/), and this project uses [semantic versioning](https://semver.org/spec/v2.0.0.html).

## [0.1.0] - 2026-12-15

### Added

- Look-ahead-free bar backtesting toolkit: FVG and IFVG detectors, CRT four-branch logic, SMT pair alignment, and an opening-range breakout engine (`classic`, `second_break`, `fail_flip`, `candle_dir`).
- CSV loading for UTC, bar-open labelled OHLC, resampling, and higher-timeframe alignment that exposes a bar only after it has closed.
- Session helpers (timezone conversion, trading-day roll, session buckets) and range volatility `(High−Low)/Close×100`.
- Lookahead self-checks: truncation recompute and future-poison tests, plus a negative control that must fail.
- Synthetic OHLC generator, five examples, a command-line interface, and unit tests.
- Continuous integration on Python 3.10, 3.11, 3.12, and 3.13.

This release contains no market data and no trading results. Numbers printed by the examples come from the random generator and are not performance figures.

[0.1.0]: https://github.com/yueshopeng-boop/backtest-kit/releases/tag/v0.1.0
