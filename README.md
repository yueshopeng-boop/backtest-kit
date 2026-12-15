# backtest-kit

**[English](#english) | [中文](#中文)**

---

## English

A small, dependency-light Python toolkit for **look-ahead-free bar backtests**:

| Module | What it does |
|---|---|
| `backtest_kit.data` | CSV loading (UTC, bar-open labelled), validation, resampling, safe higher-timeframe alignment |
| `backtest_kit.timeutils` | UTC → any IANA zone (DST aware), session buckets, trading-day roll, volatility `(High−Low)/Close×100` |
| `backtest_kit.patterns` | **FVG** (confirmed only after bar 3 closes), **IFVG**, **CRT** four-branch logic, **SMT** pair alignment — each with an explicit "known at" timestamp |
| `backtest_kit.orb` | Opening-Range-Breakout engine: `classic` / `second_break` / `fail_flip` / `candle_dir` modes, generic parameters |
| `backtest_kit.lookahead` | Self-check tools: **truncation recompute** and **future-poison** tests (+ a negative control) |
| `backtest_kit.stats`, `backtest_kit.synthetic` | R-multiple summaries; random OHLC generator for demos/tests |

This repository contains **no market data and no trading results**. All examples run on randomly generated synthetic bars. The numbers they print are meaningless; they only show the API. Default parameter values are illustrative examples, not recommendations. Nothing here is financial advice.

### Install

```bash
git clone <this repo> && cd backtest-kit
python -m venv .venv && source .venv/bin/activate      # Windows: .venv\Scripts\activate
pip install -r requirements.txt                          # numpy, pandas, tzdata
pip install -e .                                         # optional: enables `python -m backtest_kit` / `backtest-kit`
```

Python ≥ 3.9. Examples also run straight from a checkout without installing.

### Data format expected

A CSV with a header row and one row per bar:

```csv
time,open,high,low,close,volume
2024-01-01T00:00:00Z,1000.00,1000.35,999.80,1000.10,212
```

* **`time` = UTC timestamp of the bar OPEN.** (A bar labelled 09:30 covers 09:30:00–09:30:59 for 1-minute data.) Everything is converted to a local zone only where needed.
* `volume` is optional. Header names are case/underscore insensitive; separate `date` + `time` columns and bid/ask column sets (`OpenBid, HighBid, LowBid, CloseBid`, … via `price="bid"|"ask"|"mid"`) are also accepted. Use `time_format` for ambiguous date formats.
* Rows are sorted, de-duplicated and bars with `high < low` are dropped on load.

`examples/data/sample_format.csv` shows the layout (synthetic).

### How look-ahead is avoided

1. **Bars are labelled by open and only *known* at close.** Every detector returns a timestamp (`confirmed_at`, `setup_known_at`, `known_at` …) equal to the close time of the bar that completes the pattern. An FVG needs three closed bars; the CRT setup is known when C2 closes and its outcome when C3 closes.
2. **Signal on close, fill on next open.** The ORB engine detects breakouts on a bar close and fills at the next bar's open (+ slippage). Stops/targets are fixed at signal time. Same-bar stop/target ties resolve to the **stop**. Gaps through a stop exit at the open.
3. **Higher-timeframe context only when closed.** `align_htf_to_ltf` exposes an HTF bar only to LTF bars that open at/after its close. Daily features (ATR, narrow-day) use previous completed days only. Positions still open at the very end of the data are dropped, never marked with unknown prices.
4. **Prove it, don't assume it.** `lookahead_check` re-runs any function (a) on data **truncated** at a cut bar and (b) on data whose **future bars are replaced by garbage**, then requires that everything already *known* at the cut is byte-for-byte identical. Cuts are placed exactly at the bar where sampled events become known (must be present) and one bar before (must be absent). A deliberately contaminated function is included as a negative control and must fail.

### Quick start

```bash
python examples/make_synthetic_data.py       # writes examples/data/*.csv (random data)
python examples/01_fvg_ifvg.py               # FVG / IFVG detection with known-at times
python examples/02_crt_smt.py                # CRT 4-branch + SMT stats
python examples/03_orb.py                    # all ORB modes
python examples/04_session_volatility.py     # UTC→New York, sessions, (H−L)/C×100
python examples/05_lookahead_checks.py       # truncation + poison tests (exit code 0 = all good)
pip install pytest && pytest -q              # unit tests
```

### Library usage

```python
from backtest_kit import load_ohlc, resample_ohlc, OrbConfig, run_orb, summarize_trades, check_orb
from backtest_kit.patterns import detect_fvgs, detect_ifvgs, evaluate_crt

df = load_ohlc("my_1m_bars.csv")                       # UTC, open-labelled
cfg = OrbConfig(mode="second_break", tz="America/New_York", or_start="09:30", or_minutes=15, rr=2.0)
trades = run_orb(df, cfg)
print(summarize_trades(trades))
assert check_orb(df, cfg)["ok"]                        # prove no look-ahead on YOUR data

m15 = resample_ohlc(df, "15min")
fvgs = detect_fvgs(m15)                                # use rows only when now >= fvgs.confirmed_at
```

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

### Notes

* **Semantics are documented in each module's docstring**, e.g. what "IFVG" means here (first full-body cover of the gap by an opposite-colour bar; wick-only never counts) and the four CRT branches. Other communities define these patterns slightly differently — read before comparing numbers.
* CRT/SMT "hit rates" must be compared with a random baseline (run the synthetic example to see one).
* Session buckets in `EXAMPLE_SESSIONS` are only an example; pass your own `{name: (start_hour, end_hour)}`.
* Costs: `slippage` (price units per fill), `commission` (per side per unit), `point_value`. Results are reported in R multiples relative to signal-time risk.
* Tests: `pytest -q`.

License: MIT.

---

## 中文

一个轻量的 Python 工具包，用来做**没有未来函数的 K 线回测**：

| 模块 | 作用 |
|---|---|
| `backtest_kit.data` | 读取 CSV（UTC、以 K 线开盘时间标注）、校验、重采样、安全的高周期对齐 |
| `backtest_kit.timeutils` | UTC 转任意 IANA 时区（含夏令时）、时段划分、交易日滚动、波动率 `(最高−最低)/收盘×100` |
| `backtest_kit.patterns` | **FVG**（第三根收线后才确认）、**IFVG**、**CRT** 四分支、**SMT** 对齐；每个信号都带“何时才可知”的时间戳 |
| `backtest_kit.orb` | 开盘区间突破（ORB）引擎：`classic` 经典 / `second_break` 二次突破 / `fail_flip` 失败反手 / `candle_dir` 方向烛，参数通用 |
| `backtest_kit.lookahead` | 未来函数自检：**截断重算**与**未来数据投毒**两种测试（带反例对照） |
| `backtest_kit.stats`、`backtest_kit.synthetic` | R 倍数统计；随机合成行情生成器（演示/测试用） |

本仓库**不含任何行情数据和交易结果**。所有示例都跑在随机生成的合成 K 线上，输出的数字没有任何意义，只用来演示接口。默认参数仅为示例，不是推荐。本项目不构成投资建议。

### 安装

```bash
git clone <本仓库地址> && cd backtest-kit
python -m venv .venv && source .venv/bin/activate      # Windows: .venv\Scripts\activate
pip install -r requirements.txt                          # numpy, pandas, tzdata
pip install -e .                                         # 可选：启用 python -m backtest_kit / backtest-kit 命令
```

需要 Python ≥ 3.9。不安装也可以直接在仓库目录里运行 examples。

### 数据格式

带表头的 CSV，每行一根 K 线：

```csv
time,open,high,low,close,volume
2024-01-01T00:00:00Z,1000.00,1000.35,999.80,1000.10,212
```

* **`time` 是 K 线“开盘”时间，UTC。**（1 分钟数据里标 09:30 的那根覆盖 09:30:00–09:30:59。）需要时才转换为本地时区。
* `volume` 可选。表头不区分大小写和下划线；也支持分开的 `date` + `time` 两列，以及买价/卖价列（`OpenBid, HighBid, LowBid, CloseBid` 等，通过 `price="bid"|"ask"|"mid"` 选择）。日期格式有歧义时用 `time_format` 指定。
* 读取时会排序、去重，并丢弃 `high < low` 的坏棒。

格式样例见 `examples/data/sample_format.csv`（合成数据）。

### 怎样避免未来函数

1. **K 线以开盘时间标注，收盘后才“已知”。** 每个检测器都返回一个时间戳（`confirmed_at`、`setup_known_at`、`known_at` 等），等于完成该形态的那根 K 线的收盘时间。FVG 需要三根都收线；CRT 的形成在 C2 收线时已知，结果在 C3 收线时才已知。
2. **收盘出信号，下一根开盘成交。** ORB 引擎在某根 K 线收盘时判断突破，下一根开盘价（加滑点）成交；止损和止盈在信号时刻就固定。同一根 K 线内止损、止盈都触及时按**止损**算；开盘跳空越过止损则按开盘价出场。
3. **高周期信息只在收线后可用。** `align_htf_to_ltf` 只把已收盘的高周期 K 线暴露给开盘时间不早于其收盘的低周期 K 线；日线特征（ATR、窄幅日）只用之前已完成的交易日；数据末尾仍未平仓的单会被丢弃，不会用未知价格估值。
4. **用测试证明，而不是想当然。** `lookahead_check` 对任意函数做两种重跑：(a) 在某根 K 线处把数据**截断**；(b) 把该处之后的**未来 K 线替换成乱数**。然后要求截断点时刻“已知”的结果与全量数据结果完全一致。切点正好落在抽样信号变为已知的那根 K 线（此时必须出现），以及前一根（此时必须不出现）。仓库里还有一个故意带未来函数的反例，检测器必须判它不通过。

### 快速开始

```bash
python examples/make_synthetic_data.py       # 生成 examples/data/*.csv（随机数据）
python examples/01_fvg_ifvg.py               # FVG / IFVG 检测及“已知时间”
python examples/02_crt_smt.py                # CRT 四分支 + SMT 统计
python examples/03_orb.py                    # 全部 ORB 模式
python examples/04_session_volatility.py     # UTC→纽约时间、时段、(H−L)/C×100
python examples/05_lookahead_checks.py       # 截断 + 投毒测试（退出码 0 表示全部通过）
pip install pytest && pytest -q              # 单元测试
```

### 代码用法

```python
from backtest_kit import load_ohlc, resample_ohlc, OrbConfig, run_orb, summarize_trades, check_orb
from backtest_kit.patterns import detect_fvgs, detect_ifvgs, evaluate_crt

df = load_ohlc("my_1m_bars.csv")                       # UTC，开盘时间标注
cfg = OrbConfig(mode="second_break", tz="America/New_York", or_start="09:30", or_minutes=15, rr=2.0)
trades = run_orb(df, cfg)
print(summarize_trades(trades))
assert check_orb(df, cfg)["ok"]                        # 在你自己的数据上证明没有未来函数

m15 = resample_ohlc(df, "15min")
fvgs = detect_fvgs(m15)                                # 只有当前时间 >= fvgs.confirmed_at 才能使用该行
```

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

### 说明

* **各形态的精确定义写在对应模块的 docstring 里**，例如这里的 IFVG 指“首根以实体完整覆盖缺口的反色 K 线”（只有影线穿过不算），以及 CRT 的四个分支。不同社区对这些形态的定义略有差别，对比数字前请先看定义。
* CRT/SMT 的“命中率”必须和随机基准对照（跑一遍合成数据示例就能看到基准）。
* `EXAMPLE_SESSIONS` 里的时段划分只是示例，可传入自己的 `{名称: (起始小时, 结束小时)}`。
* 成本参数：`slippage`（每次成交的价格滑点）、`commission`（单边每单位）、`point_value`。结果以相对信号时刻风险的 R 倍数表示。
* 测试：`pytest -q`。

许可证：MIT。
