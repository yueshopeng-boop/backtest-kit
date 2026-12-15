# backtest-kit

[![CI](https://github.com/yueshopeng-boop/backtest-kit/actions/workflows/ci.yml/badge.svg)](https://github.com/yueshopeng-boop/backtest-kit/actions/workflows/ci.yml)
![Python 3.10 | 3.11 | 3.12 | 3.13](https://img.shields.io/badge/python-3.10%20%7C%203.11%20%7C%203.12%20%7C%203.13-3776AB)
![License: MIT](https://img.shields.io/badge/license-MIT-green)

**[English](#english) | [中文](#中文)**

> Not financial advice. This repository has no market data and no trading results. Default parameters are examples of the API, not recommendations.

---

## English

backtest-kit is a small Python library for look-ahead-free bar backtesting. Fair-value-gap (FVG / IFVG), candle-range (CRT), and SMT detectors, plus an opening-range breakout (ORB) engine, each stamp the time a signal is actually known. Built-in lookahead self-checks recompute that work on truncated bars and on bars whose future has been replaced with garbage, and require the already-known output to match.

### Install

Python 3.10 or newer. From the repository URL:

```bash
pip install git+https://github.com/yueshopeng-boop/backtest-kit
```

That installs the library and the `backtest-kit` command (`numpy`, `pandas`, `tzdata`). From a clone, with tests and Ruff:

```bash
git clone https://github.com/yueshopeng-boop/backtest-kit && cd backtest-kit
python -m venv .venv && source .venv/bin/activate      # Windows: .venv\Scripts\activate
pip install -e ".[dev]"
```

`pip install -r requirements-dev.txt` is the same runtime set plus `pytest` and `ruff`, without the editable install.

### Five-minute quickstart

No clone needed. The generator writes random bars, not a market file:

```bash
backtest-kit synth --out /tmp/synth.csv --days 15 --seed 7
backtest-kit orb --csv /tmp/synth.csv --mode classic --or-start 09:30 --or-minutes 15 --rr 2
backtest-kit check --csv /tmp/synth.csv --what orb --mode classic
```

From a clone, the five examples use the same generator. The numbers they print are meaningless; they only show the API.

```bash
python examples/make_synthetic_data.py       # writes examples/data/*.csv (random data)
python examples/01_fvg_ifvg.py               # FVG / IFVG with known-at times
python examples/02_crt_smt.py                # CRT four branches + SMT
python examples/03_orb.py                    # every ORB mode
python examples/04_session_volatility.py     # UTC → New York, sessions, (H−L)/C×100
python examples/05_lookahead_checks.py       # truncation + poison tests (exit 0 = all good)
pytest -q
```

![Cumulative R of the classic ORB engine on synthetic random bars. Not a trading result.](docs/images/orb_equity_curve.png)

![Lookahead self-check summary on synthetic bars, including a negative control that must fail.](docs/images/lookahead_checks.png)

Regenerate the pictures with `python docs/make_figures.py` (needs matplotlib, which is not a library dependency).

In code:

```python
from backtest_kit import load_ohlc, resample_ohlc, OrbConfig, run_orb, summarize_trades, check_orb
from backtest_kit.patterns import detect_fvgs, detect_ifvgs, evaluate_crt

df = load_ohlc("my_1m_bars.csv")  # UTC, open-labelled
cfg = OrbConfig(mode="second_break", tz="America/New_York", or_start="09:30", or_minutes=15, rr=2.0)
trades = run_orb(df, cfg)
print(summarize_trades(trades))
assert check_orb(df, cfg)["ok"]  # prove no look-ahead on YOUR data

m15 = resample_ohlc(df, "15min")
fvgs = detect_fvgs(m15)  # use rows only when now >= fvgs.confirmed_at
```

### Features

| Module | What it does |
| --- | --- |
| `backtest_kit.data` | CSV loading (UTC, bar-open labelled), validation, resampling, safe higher-timeframe alignment |
| `backtest_kit.timeutils` | UTC → any IANA zone (DST aware), session buckets, trading-day roll, volatility `(High−Low)/Close×100` |
| `backtest_kit.patterns` | **FVG** (confirmed only after bar 3 closes), **IFVG**, **CRT** four-branch logic, **SMT** pair alignment — each with an explicit "known at" timestamp |
| `backtest_kit.orb` | Opening-range breakout: `classic` / `second_break` / `fail_flip` / `candle_dir`, generic parameters |
| `backtest_kit.lookahead` | Self-checks: **truncation recompute** and **future-poison** tests, plus a negative control |
| `backtest_kit.stats`, `backtest_kit.synthetic` | R-multiple summaries; random OHLC generator for demos and tests |

### How lookahead is prevented

1. **Bars are labelled by open and only known at close.** Every detector returns a timestamp (`confirmed_at`, `setup_known_at`, `known_at`, …) equal to the close time of the bar that completes the pattern. An FVG needs three closed bars. The CRT setup is known when C2 closes, and its outcome when C3 closes.
2. **Signal on close, fill on the next open.** The ORB engine detects a breakout on a bar close and fills at the next bar's open (plus slippage). Stops and targets are fixed at signal time. If the same bar touches both stop and target, the **stop** wins. A gap through a stop exits at the open.
3. **Higher-timeframe context only after that bar has closed.** `align_htf_to_ltf` exposes an HTF bar only to LTF bars that open at or after its close. Daily features (ATR, narrow-day) use previous completed days only. A position still open at the end of the file is dropped, not marked with an unknown price.
4. **The checks have to pass.** `lookahead_check` re-runs a function on data **truncated** at a cut bar, and again on data whose **future bars are replaced by garbage**. Everything already known at the cut must match the full-sample result. Cuts sit on the bar where a sampled event becomes known (it must be present) and one bar earlier (it must be absent). A deliberately contaminated function is included as a negative control and must fail.

Semantics are in each module's docstring. "IFVG" here means the first opposite-colour bar whose **body** covers the gap; a wick alone does not count. Other communities define these names differently.

CRT and SMT hit rates on real data only mean something next to a random baseline. Run the synthetic example to see one. `EXAMPLE_SESSIONS` is only an example; pass your own `{name: (start_hour, end_hour)}`.

Costs: `slippage` (price units per fill), `commission` (per side per unit), `point_value`. Results are R multiples of the risk fixed at signal time.

### CSV data format

A header row and one row per bar:

```csv
time,open,high,low,close,volume
2024-01-01T00:00:00Z,1000.00,1000.35,999.80,1000.10,212
```

- **`time` is the UTC timestamp of the bar open.** A 1-minute bar labelled 09:30 covers 09:30:00–09:30:59. Values are converted to a local zone only where a session or an opening range needs it.
- `volume` is optional. Header names are case- and underscore-insensitive. Separate `date` and `time` columns are accepted, as are bid/ask sets (`OpenBid`, `HighBid`, `LowBid`, `CloseBid`, …) selected with `price="bid"|"ask"|"mid"`. Use `time_format` when the timestamp text is ambiguous.
- Loading sorts rows, drops duplicate timestamps, and drops bars with `high < low`.

`examples/data/sample_format.csv` is a short synthetic sample of that layout. The generator's other CSVs are gitignored.

### CLI

```bash
python -m backtest_kit orb   --csv bars.csv --mode classic --or-start 09:30 --or-minutes 15 --rr 2 --trades-out out/trades.csv
python -m backtest_kit fvg   --csv bars.csv --resample 15min --ifvg
python -m backtest_kit crt   --csv bars_d1.csv
python -m backtest_kit smt   --a a_d1.csv --b b_d1.csv --freq D
python -m backtest_kit vol   --csv bars.csv --tz America/New_York
python -m backtest_kit check --csv bars.csv --what orb --mode classic
python -m backtest_kit synth --out examples/data/my_synth.csv --days 40
```

`python -m backtest_kit <command> --help` lists every flag. Nothing in the CLI points at a built-in market file.

### Roadmap

- Keep the lookahead self-checks as the contract when a detector changes. A behavior change needs a test that names the bar on which the signal becomes known.
- Clearer failure reports from `lookahead_check` (which cut, which column).
- Optional static type checking in CI. matplotlib stays outside the install; the figure script can grow without becoming a dependency.
- More synthetic CSV fixtures for odd headers (`date` + `time`, bid/ask), still with no market data.

Not on the roadmap: broker connections, live orders, or a library of personal strategies.

### Disclaimer

backtest-kit is software for researching bar logic without look-ahead. It is not financial advice, not a solicitation, and not a record of anyone's trading. Example parameters are illustrative. Output on synthetic bars is not a performance figure. You are responsible for any data you load and for any decision you make.

License: MIT. See [LICENSE](LICENSE), [CONTRIBUTING.md](CONTRIBUTING.md), [SECURITY.md](SECURITY.md), and [CHANGELOG.md](CHANGELOG.md).

---

## 中文

backtest-kit 是一个小型 Python 库，用来做没有未来函数的 K 线回测。FVG / IFVG、CRT、SMT 检测器和开盘区间突破（ORB）引擎都会标出信号真正“可知”的时间。内置的未来函数自检会在截断后的数据上、以及把未来 K 线换成乱数的数据上重算，并要求已经可知的结果与全量结果一致。

### 安装

需要 Python 3.10 或更高版本。从仓库地址安装：

```bash
pip install git+https://github.com/yueshopeng-boop/backtest-kit
```

这会安装库和 `backtest-kit` 命令（依赖 `numpy`、`pandas`、`tzdata`）。克隆仓库后，连同测试和 Ruff：

```bash
git clone https://github.com/yueshopeng-boop/backtest-kit && cd backtest-kit
python -m venv .venv && source .venv/bin/activate      # Windows: .venv\Scripts\activate
pip install -e ".[dev]"
```

`pip install -r requirements-dev.txt` 是同一套运行依赖再加上 `pytest` 和 `ruff`，不做可编辑安装。

### 五分钟上手

不必克隆。生成器写出的是随机 K 线，不是行情文件：

```bash
backtest-kit synth --out /tmp/synth.csv --days 15 --seed 7
backtest-kit orb --csv /tmp/synth.csv --mode classic --or-start 09:30 --or-minutes 15 --rr 2
backtest-kit check --csv /tmp/synth.csv --what orb --mode classic
```

克隆后的五个示例用的是同一个生成器。打印出来的数字没有意义，只用来演示接口。

```bash
python examples/make_synthetic_data.py       # 生成 examples/data/*.csv（随机数据）
python examples/01_fvg_ifvg.py               # FVG / IFVG 以及“已知时间”
python examples/02_crt_smt.py                # CRT 四分支 + SMT
python examples/03_orb.py                    # 全部 ORB 模式
python examples/04_session_volatility.py     # UTC→纽约、时段、(最高−最低)/收盘×100
python examples/05_lookahead_checks.py       # 截断 + 投毒测试（退出码 0 表示全部通过）
pytest -q
```

![经典 ORB 在合成随机 K 线上的累计 R。不是交易结果。](docs/images/orb_equity_curve.png)

![合成数据上的未来函数自检摘要，包含一个必须失败的反例。](docs/images/lookahead_checks.png)

需要重画图片时运行 `python docs/make_figures.py`（需要 matplotlib，它不是本库的依赖）。

代码里：

```python
from backtest_kit import load_ohlc, resample_ohlc, OrbConfig, run_orb, summarize_trades, check_orb
from backtest_kit.patterns import detect_fvgs, detect_ifvgs, evaluate_crt

df = load_ohlc("my_1m_bars.csv")  # UTC，开盘时间标注
cfg = OrbConfig(mode="second_break", tz="America/New_York", or_start="09:30", or_minutes=15, rr=2.0)
trades = run_orb(df, cfg)
print(summarize_trades(trades))
assert check_orb(df, cfg)["ok"]  # 在你自己的数据上证明没有未来函数

m15 = resample_ohlc(df, "15min")
fvgs = detect_fvgs(m15)  # 只有当前时间 >= fvgs.confirmed_at 才能使用该行
```

### 功能

| 模块 | 作用 |
| --- | --- |
| `backtest_kit.data` | 读取 CSV（UTC、以 K 线开盘时间标注）、校验、重采样、安全的高周期对齐 |
| `backtest_kit.timeutils` | UTC 转任意 IANA 时区（含夏令时）、时段划分、交易日滚动、波动率 `(最高−最低)/收盘×100` |
| `backtest_kit.patterns` | **FVG**（第三根收线后才确认）、**IFVG**、**CRT** 四分支、**SMT** 对齐；每个信号都带“何时才可知”的时间戳 |
| `backtest_kit.orb` | 开盘区间突破：`classic` 经典 / `second_break` 二次突破 / `fail_flip` 失败反手 / `candle_dir` 方向烛，参数通用 |
| `backtest_kit.lookahead` | 自检：**截断重算**与**未来数据投毒**，并带一个反例对照 |
| `backtest_kit.stats`、`backtest_kit.synthetic` | R 倍数统计；随机合成 K 线生成器（演示和测试用） |

### 怎样避免未来函数

1. **K 线以开盘时间标注，收盘后才“已知”。** 每个检测器都返回一个时间戳（`confirmed_at`、`setup_known_at`、`known_at` 等），等于完成该形态的那根 K 线的收盘时间。FVG 需要三根都收线。CRT 的形成在 C2 收线时已知，结果在 C3 收线时才已知。
2. **收盘出信号，下一根开盘成交。** ORB 在某根 K 线收盘时判断突破，下一根开盘价（加滑点）成交。止损和止盈在信号时刻就固定。同一根 K 线里止损和止盈都被碰到时，按**止损**计算。开盘跳空越过止损则按开盘价出场。
3. **高周期信息只在该根 K 线收盘之后可用。** `align_htf_to_ltf` 只把已收盘的高周期 K 线暴露给开盘时间不早于其收盘的低周期 K 线。日线特征（ATR、窄幅日）只用之前已经完成的交易日。数据末尾仍未平仓的单会被丢弃，不会用未知价格去估值。
4. **自检必须通过。** `lookahead_check` 把函数重跑两遍：(a) 在某一根 K 线处把数据**截断**；(b) 把该处之后的**未来 K 线换成乱数**。截断点当时已经可知的结果必须和全量结果一致。切点落在抽样信号变为已知的那一根（此时必须出现），以及再往前一根（此时必须不出现）。仓库里有一个故意使用未来数据的反例，检测器必须判它不通过。

每种形态的精确定义写在对应模块的 docstring 里。这里的 IFVG 指“第一根以实体完整覆盖缺口的反色 K 线”，只有影线穿过不算。不同社区的定义可能不一样，对比数字之前先看定义。

真实数据上的 CRT / SMT 命中率，只有和随机基准放在一起才有意义。跑一遍合成示例就能看到这样的基准。`EXAMPLE_SESSIONS` 只是示例，可以传入自己的 `{名称: (起始小时, 结束小时)}`。

成本参数：`slippage`（每次成交的价格滑点）、`commission`（单边每单位）、`point_value`。结果是相对信号时刻风险的 R 倍数。

### CSV 数据格式

带表头，每行一根 K 线：

```csv
time,open,high,low,close,volume
2024-01-01T00:00:00Z,1000.00,1000.35,999.80,1000.10,212
```

- **`time` 是 K 线开盘时间，UTC。** 1 分钟数据里标着 09:30 的那根覆盖 09:30:00–09:30:59。只有在计算时段或开盘区间时才转换到本地时区。
- `volume` 可选。表头不区分大小写和下划线。也支持分开的 `date` 与 `time` 两列，以及买价/卖价列（`OpenBid`、`HighBid`、`LowBid`、`CloseBid` 等），用 `price="bid"|"ask"|"mid"` 选择。时间文本有歧义时用 `time_format`。
- 读取时会排序、去掉重复时间戳，并丢弃 `high < low` 的 K 线。

`examples/data/sample_format.csv` 是这种格式的一小段合成样例。生成器写出的其他 CSV 被 git 忽略。

### 命令行

```bash
python -m backtest_kit orb   --csv bars.csv --mode classic --or-start 09:30 --or-minutes 15 --rr 2 --trades-out out/trades.csv
python -m backtest_kit fvg   --csv bars.csv --resample 15min --ifvg
python -m backtest_kit crt   --csv bars_d1.csv
python -m backtest_kit smt   --a a_d1.csv --b b_d1.csv --freq D
python -m backtest_kit vol   --csv bars.csv --tz America/New_York
python -m backtest_kit check --csv bars.csv --what orb --mode classic
python -m backtest_kit synth --out examples/data/my_synth.csv --days 40
```

`python -m backtest_kit <command> --help` 会列出全部参数。命令行不会指向任何内置行情文件。

### 路线图

- 检测逻辑若有改动，未来函数自检就是契约。行为变化需要一条测试，写明信号在哪一根 K 线才变为已知。
- 让 `lookahead_check` 的失败信息更清楚（哪一个切点、哪一列）。
- CI 里可选的静态类型检查。matplotlib 继续留在安装之外，画图脚本可以扩展，但不进入依赖。
- 为奇怪的表头（`date` + `time`、买卖价）补充合成 CSV 样例，仍然不加入行情数据。

不在路线图里的：券商连接、实盘下单、个人策略集合。

### 免责声明

backtest-kit 是用来研究“K 线逻辑能否避免未来函数”的软件。它不是投资建议，不是招揽，也不是任何人的交易记录。示例参数只为演示接口。合成 K 线上的输出不是业绩。你对自己加载的数据和随后做的决定负责。

许可证：MIT。另见 [LICENSE](LICENSE)、[CONTRIBUTING.md](CONTRIBUTING.md)、[SECURITY.md](SECURITY.md)、[CHANGELOG.md](CHANGELOG.md)。
