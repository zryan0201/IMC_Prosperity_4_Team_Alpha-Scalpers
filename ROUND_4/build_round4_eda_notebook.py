from __future__ import annotations

from pathlib import Path

import nbformat as nbf


ROOT = (Path(__file__).resolve().parent / '.')
NOTEBOOK_PATH = ROOT / "round4_data_eda.ipynb"


def md(text: str):
    return nbf.v4.new_markdown_cell(text)


def code(text: str):
    return nbf.v4.new_code_cell(text)


cells = [
    md(
        """# Round 4 Data EDA

这份 notebook 的目标不是只画几张漂亮图，而是把 Round 4 的公开数据拆成真正能落到策略的研究框架。

我们按 5 层来看：

1. 价格结构：这个 product 更像均值回复、趋势、还是事件驱动？
2. 对手方结构：哪些 `Mark xx` 真有信息，哪些只是噪音？
3. 产品联动：`VE` 和 vouchers 到底谁带谁，哪些 strike 值得做？
4. 执行结构：哪些 edge 能反复成交，哪些只是看起来很美？
5. Alpha map：把研究结果收敛成可以放进策略的候选 alpha。

建议你们每次改策略之前，先从这里看三件事：

- strongest alpha 在哪里
- weakest day 在哪里
- 这个 alpha 是 trader-level 还是 pair-event level
"""
    ),
    code(
        """from pathlib import Path

import matplotlib.pyplot as plt
import pandas as pd
import seaborn as sns
from IPython.display import Markdown, display

from round4_eda_utils import (
    ANCHORS,
    CORE_PRODUCTS,
    DEFAULT_HORIZONS,
    OPTION_PRODUCTS,
    alpha_scorecard,
    anchor_response_table,
    build_whole_market_state,
    counterparty_markout_table,
    cross_product_signal_response,
    load_round4_data,
    momentum_response_table,
    option_chain_summary,
    pair_markout_table,
    phase_leader_capture_table,
    phase_signal_alignment_table,
    plot_bucket_response,
    plot_counterparty_heatmap,
    plot_option_smile,
    plot_pair_heatmap,
    plot_price_triptych,
    plot_time_bucket_heatmap,
    plot_trade_tape,
    product_overview,
    regime_window_return_table,
    signal_response_table,
    signal_alignment_table,
    signal_persistence_table,
    time_bucket_markout_table,
    trade_size_markout_table,
)

sns.set_theme(style="whitegrid", context="talk")
pd.set_option("display.max_rows", 200)
pd.set_option("display.max_columns", 80)
pd.set_option("display.width", 180)

DATA_DIR = Path("Data")
prices, trades = load_round4_data(DATA_DIR)

print("prices shape:", prices.shape)
print("trades shape:", trades.shape)
print("products:", sorted(prices["product"].unique().tolist()))
print("buyers:", sorted(trades["buyer"].dropna().unique().tolist()))
"""
    ),
    code(
        """display(Markdown("## 数据概览"))

overview = product_overview(prices, trades)
display(overview.round(2))

display(Markdown(
    \"\"\"
快速读法：

- `avg_spread` 看这个产品天然好不好做市
- `mid_std` 看日内波动大不大
- `trade_events` 看有没有足够多的机会
- `avg_trade_qty` 看流是碎单还是成规模
\"\"\"
))
"""
    ),
    md(
        """## 1. 价格结构

这部分先回答最底层的问题：每个 product 的价格自己是怎么动的。

如果这里都没看清楚，后面所有 quote、target、inventory 管理都只是在碰运气。
"""
    ),
    code(
        """for product in CORE_PRODUCTS:
    anchor = ANCHORS.get(product)
    display(Markdown(f"### {product} | 三天价格结构"))
    fig, _ = plot_price_triptych(prices, product=product, anchor=anchor)
    plt.show()
"""
    ),
    code(
        """display(Markdown("### 价格信号响应：anchor / imbalance / momentum"))

for product in ["HYDROGEL_PACK", "VELVETFRUIT_EXTRACT"]:
    display(Markdown(f"#### {product}"))
    anchor_table = anchor_response_table(prices, product, horizon=5000)
    imbalance_table = signal_response_table(prices, product, "imbalance", horizon=5000, bins=7)
    momentum_table = momentum_response_table(prices, product, lookback=500, horizon=5000)

    display(Markdown("anchor deviation -> future move"))
    display(anchor_table.round(3))
    fig, _ = plot_bucket_response(anchor_table, f"{product} | anchor response | h=5000")
    plt.show()

    display(Markdown("L1 imbalance -> future move"))
    display(imbalance_table.round(3))
    fig, _ = plot_bucket_response(imbalance_table, f"{product} | imbalance response | h=5000")
    plt.show()

    display(Markdown("short-term momentum -> future move"))
    display(momentum_table.round(3))
    fig, _ = plot_bucket_response(momentum_table, f"{product} | momentum response | h=5000")
    plt.show()
"""
    ),
    md(
        """## 2. 对手方结构

Round 4 相比 Round 3 最重要的新增信息就在这里。

这部分要回答：

- 哪些 trader 是稳定的正 alpha
- 哪些 trader 更适合反着做
- 哪些机会不是单个 trader，而是某个 `buyer -> seller` 组合
"""
    ),
    code(
        """HORIZON = 5000

for product in ["HYDROGEL_PACK", "VELVETFRUIT_EXTRACT", "VEV_4000"]:
    display(Markdown(f"### {product} | counterparty leaderboard"))
    buyer_table = counterparty_markout_table(trades, symbols=[product], party="buyer", min_events=8)
    seller_table = counterparty_markout_table(trades, symbols=[product], party="seller", min_events=8)

    display(Markdown("buyer-side markout"))
    display(buyer_table.sort_values(f"m{HORIZON}", ascending=False).round(3))
    if not buyer_table.empty:
        fig, _ = plot_counterparty_heatmap(
            buyer_table.sort_values(f"m{HORIZON}", ascending=False),
            party_col="buyer",
            value_cols=[f"m1000", f"m5000", f"m10000"],
            title=f"{product} | buyer markout heatmap",
        )
        plt.show()

    display(Markdown("seller-side markout"))
    display(seller_table.sort_values(f"m{HORIZON}", ascending=False).round(3))
    if not seller_table.empty:
        fig, _ = plot_counterparty_heatmap(
            seller_table.sort_values(f"m{HORIZON}", ascending=False),
            party_col="seller",
            value_cols=[f"m1000", f"m5000", f"m10000"],
            title=f"{product} | seller markout heatmap",
        )
        plt.show()
"""
    ),
    code(
        """display(Markdown("### Pair-event 结构：谁从谁手里买最值钱"))

for product in ["HYDROGEL_PACK", "VELVETFRUIT_EXTRACT", "VEV_4000"]:
    pair_table = pair_markout_table(trades, product, min_events=6)
    display(Markdown(f"#### {product} | pair flow table"))
    display(pair_table.sort_values("buyer_m5000", ascending=False).round(3))
    if not pair_table.empty:
        fig, _ = plot_pair_heatmap(
            pair_table,
            value_col="buyer_m5000",
            title=f"{product} | pair heatmap | buyer m5000",
        )
        plt.show()
"""
    ),
    code(
        """display(Markdown("### 像截图那样直接看 trade tape"))

FOCUS = {
    "HYDROGEL_PACK": ["Mark 14", "Mark 38"],
    "VELVETFRUIT_EXTRACT": ["Mark 01", "Mark 14", "Mark 55", "Mark 67"],
    "VEV_4000": ["Mark 14", "Mark 38"],
}

for product, focus_traders in FOCUS.items():
    display(Markdown(f"#### {product} | focus traders tape"))
    fig, _ = plot_trade_tape(
        prices,
        trades,
        product=product,
        day=1,
        focus_traders=focus_traders,
        min_qty=1,
    )
    plt.show()
"""
    ),
    md(
        """## 3. 产品联动

这一块重点看 `VE` 和整条 voucher chain 的关系。

我们最关心的是：

- 哪些 strike 真有流动性
- 哪些 strike 的隐波最稳定
- 哪些 wings 只是看起来多，实际上没什么机会
"""
    ),
    code(
        """display(Markdown("### Option chain 概览"))

chain = option_chain_summary(prices, trades)
display(chain.round(3))

display(Markdown("### 每天的 implied vol smile"))
fig, _ = plot_option_smile(chain)
plt.show()

display(Markdown("### 哪些 vouchers 真有流动性"))
liquidity = (
    chain.groupby("product")
    .agg(
        strike=("strike", "first"),
        trade_events=("trade_events", "max"),
        avg_trade_qty=("avg_trade_qty", "max"),
        avg_spread=("avg_spread", "mean"),
        median_iv=("median_iv", "mean"),
        avg_delta=("avg_delta", "mean"),
    )
    .sort_values(["trade_events", "avg_trade_qty"], ascending=[False, False])
)
display(liquidity.round(3))
"""
    ),
    code(
        """display(Markdown("### `VEV_4000` 的微观价格信号"))

vev_imbalance = signal_response_table(prices, "VEV_4000", "imbalance", horizon=5000, bins=7)
vev_momentum = momentum_response_table(prices, "VEV_4000", lookback=500, horizon=5000)

display(Markdown("imbalance -> future move"))
display(vev_imbalance.round(3))
fig, _ = plot_bucket_response(vev_imbalance, "VEV_4000 | imbalance response | h=5000")
plt.show()

display(Markdown("momentum -> future move"))
display(vev_momentum.round(3))
fig, _ = plot_bucket_response(vev_momentum, "VEV_4000 | momentum response | h=5000")
plt.show()
"""
    ),
    md(
        """## 4. 执行结构

最后要把 alpha 和“能不能重复成交”连起来。

这一块不是问“信号对不对”，而是问：

- 大单和小单哪种更值钱
- 什么时段的流最值得跟
- 哪些 edge 只在某些 size / 时段里成立
"""
    ),
    code(
        """EXEC_PRODUCTS = ["HYDROGEL_PACK", "VELVETFRUIT_EXTRACT", "VEV_4000"]

for product in EXEC_PRODUCTS:
    display(Markdown(f"### {product} | size-conditioned edge"))
    size_table = trade_size_markout_table(trades, product, party="buyer")
    display(size_table.round(3))

    display(Markdown(f"### {product} | time-of-day edge"))
    time_table = time_bucket_markout_table(trades, product, party="buyer", horizon=5000, buckets=8)
    display(time_table.round(3))
    fig, _ = plot_time_bucket_heatmap(time_table, value_col="markout", title=f"{product} | buyer markout by day/time bucket")
    plt.show()
"""
    ),
    md(
        """## 5. Alpha Map

这里把前面的图和表收敛成可以直接喂给策略的候选 alpha。

读法很简单：

- `strength` 看信号强度
- `frequency` 看可重复次数
- `note` 看它更像是做 fair、做 target，还是做 pulse event
"""
    ),
    code(
        """scorecard = alpha_scorecard(prices, trades)
display(scorecard.round(3))
"""
    ),
    md(
        """## 6. Whole-Market Regime

这是这次补上的最关键一层。

前面的 EDA 更擅长回答：

- 哪个局部信号有 edge
- 哪个 trader / pair 值得跟

但我们之前缺的是：

- 这一天整体到底偏多还是偏空
- `VE` 是不是主线产品
- `HYDRO` 和哪些 vouchers 更像是在“跟随主线”
- 快信号和慢信号的持续性到底怎么样

这一层会更接近 `think as a whole`。
"""
    ),
    code(
        """display(Markdown("### `VE` 开盘状态是否决定了整天主线？"))

regime_table = regime_window_return_table(prices)
display(regime_table.round(2))

display(Markdown("#### 按 `VE` 开盘 regime 汇总跨产品表现"))
summary_cols = [c for c in regime_table.columns if c.endswith("_move")]
regime_summary = (
    regime_table.groupby(["leader_regime", "product"])[summary_cols]
    .mean()
    .reset_index()
    .sort_values(["leader_regime", "product"])
)
display(regime_summary.round(2))
"""
    ),
    code(
        """display(Markdown("### 构造一个 `VE` 主线状态：regime -> conv -> slow"))

ve_state = build_whole_market_state(prices, trades)
display(ve_state.head(10).round(3))

display(Markdown("#### 状态持续性"))
persistence = signal_persistence_table(ve_state, signal_col="conv")
display(persistence.round(3))

display(Markdown("#### `conv` 与 `slow` 的日内轨迹"))
fig, axes = plt.subplots(3, 1, figsize=(16, 10), sharex=False)
for ax, day in zip(axes, sorted(ve_state["day"].unique())):
    frame = ve_state[ve_state["day"] == day]
    ax.plot(frame["timestamp"], frame["conv"], label="conv", lw=1.4)
    ax.plot(frame["timestamp"], frame["slow"], label="slow", lw=1.2)
    ax.axhline(0.0, color="black", lw=1.0, alpha=0.5)
    ax.set_title(f"VE whole-market state | day {day} | regime={int(frame['regime'].iloc[0])} | open_avg={frame['open_avg'].iloc[0]:.2f}")
    ax.legend(loc="upper right")
    ax.grid(alpha=0.2)
plt.tight_layout()
plt.show()
"""
    ),
    code(
        """display(Markdown("### 其他产品是否真的在跟 `VE` 主线？"))

targets = ["HYDROGEL_PACK", "VEV_4000", "VEV_4500", "VEV_5000", "VEV_5100"]
alignment = signal_alignment_table(prices, ve_state, targets=targets, signal_col="conv", horizon=5000)
display(alignment.round(3))

for product in targets:
    display(Markdown(f"#### {product} | response to `VE conv`"))
    response = cross_product_signal_response(prices, ve_state, target_product=product, signal_col="conv", horizon=5000, bins=7, min_count=20)
    display(response.round(3))
    if not response.empty:
        fig, _ = plot_bucket_response(response, f"{product} | response to VE conv | h=5000")
        plt.show()
"""
    ),
    code(
        """display(Markdown("### 我们之前可能低估了哪些 strike？"))

option_targets = ["VEV_4000", "VEV_4500", "VEV_5000", "VEV_5100"]
option_alignment = signal_alignment_table(prices, ve_state, targets=option_targets, signal_col="slow", horizon=5000)
display(option_alignment.round(3))

display(Markdown(
    \"\"\"
读法：

- `alignment_spread` 越大，说明这个 strike 越跟着 `VE` 主线走
- 如果某个 strike 在 `slow` 上比 `conv` 更强，说明它更像日内 regime 杠杆，而不是纯短脉冲
\"\"\"
))
"""
    ),
    code(
        """display(Markdown("### `phase × strike`：主线在不同阶段是怎么传到各个 strike 的？"))

phase_capture = phase_leader_capture_table(
    prices,
    products=["VEV_4000", "VEV_4500", "VEV_5000", "VEV_5100", "VEV_5200"],
)
display(Markdown("#### 按天逐段看 `VE` 主线对各个 strike 的 directional capture"))
display(phase_capture.round(3))

phase_capture_summary = (
    phase_capture.groupby(["phase", "product"], as_index=False)
    .agg(
        mean_capture=("capture_ratio", "mean"),
        median_capture=("capture_ratio", "median"),
        same_direction_rate=("same_direction", "mean"),
        avg_abs_ret_bps=("product_ret_bps", lambda s: float(s.abs().mean())),
    )
    .sort_values(["phase", "mean_capture"], ascending=[True, False])
)
display(Markdown("#### 跨天平均后，哪个 strike 在这个 phase 最像主线杠杆？"))
display(phase_capture_summary.round(3))
"""
    ),
    code(
        """display(Markdown("### 哪些 phase 本身就有稳定方向？"))

phase_sign = regime_window_return_table(
    prices,
    products=["VELVETFRUIT_EXTRACT", "HYDROGEL_PACK", "VEV_4000", "VEV_4500", "VEV_5000"],
)
phase_rows = []
for _, row in phase_sign.iterrows():
    for label in ["open_to_42k", "42k_to_80k", "80k_to_close"]:
        phase_rows.append(
            {
                "day": row["day"],
                "product": row["product"],
                "leader_regime": row["leader_regime"],
                "phase": label,
                "ret_bps": row[f"{label}_ret_bps"],
                "sign": int((row[f"{label}_ret_bps"] > 0) - (row[f"{label}_ret_bps"] < 0)),
            }
        )
phase_sign_long = pd.DataFrame(phase_rows)

phase_sign_summary = (
    phase_sign_long.groupby(["product", "phase"], as_index=False)
    .agg(
        mean_ret_bps=("ret_bps", "mean"),
        sign_consistency=("sign", lambda s: float(abs(s.mean()))),
        positive_rate=("sign", lambda s: float((s > 0).mean())),
        negative_rate=("sign", lambda s: float((s < 0).mean())),
    )
    .sort_values(["product", "phase"])
)

display(Markdown("`sign_consistency = 1` 代表三天这个 phase 方向完全一致。"))
display(phase_sign_summary.round(3))
"""
    ),
    code(
        """display(Markdown("### `phase × signal`：哪个 strike 在不同 phase 最跟 `VE slow`？"))

phase_alignment = phase_signal_alignment_table(
    prices,
    ve_state,
    targets=["VEV_4000", "VEV_4500", "VEV_5000", "VEV_5100", "VEV_5200", "HYDROGEL_PACK"],
    signal_col="slow",
    horizon=5000,
)
display(phase_alignment.round(3))

for phase in phase_alignment["phase"].dropna().unique():
    display(Markdown(f"#### {phase}"))
    display(
        phase_alignment[phase_alignment["phase"] == phase]
        .sort_values("alignment_spread", ascending=False)
        .round(3)
    )
"""
    ),
    code(
        """display(Markdown("### `regime/day-conditioned` trader：哪些 trader 其实不是全局静态 prior？"))

ve_day_buyer = counterparty_markout_table(
    trades,
    symbols=["VELVETFRUIT_EXTRACT"],
    party="buyer",
    min_events=3,
    by_day=True,
)
day_regime = ve_state[["day", "regime", "open_avg"]].drop_duplicates().sort_values("day")
ve_day_buyer = ve_day_buyer.merge(day_regime, on="day", how="left")

focus = ve_day_buyer[ve_day_buyer["buyer"].isin(["Mark 01", "Mark 14", "Mark 22", "Mark 55", "Mark 67"])]
display(
    focus[
        ["day", "regime", "open_avg", "buyer", "events", "avg_qty", "m1000", "m5000", "m10000"]
    ]
    .sort_values(["buyer", "day"])
    .round(3)
)

display(Markdown(
    \"\"\"
读法：

- 如果同一个 trader 在不同 `day/regime` 下行为明显变化，就说明它不该用全局固定 prior
- 这对 `Mark 67`、部分 `Mark 22` 现象尤其重要
\"\"\"
))
"""
    ),
    md(
        """## 7. Editable Dashboard

这个 cell 是你们后面最常用的入口。

每次只改下面几个变量，就能快速重跑某个 product 的研究面板：

- `DAY`
- `PRODUCT`
- `FOCUS_TRADERS`
- `MIN_QTY`
- `HORIZON`
"""
    ),
    code(
        """DAY = 1
PRODUCT = "HYDROGEL_PACK"
FOCUS_TRADERS = ["Mark 14", "Mark 38"]
MIN_QTY = 1
HORIZON = 5000

display(Markdown(f"# Dashboard | {PRODUCT} | day {DAY}"))

anchor = ANCHORS.get(PRODUCT)
frame = prices[(prices["product"] == PRODUCT) & (prices["day"] == DAY)]
display(frame[["timestamp", "mid_price", "spread", "imbalance", "micro_gap"]].head(10).round(3))

fig, _ = plot_trade_tape(
    prices,
    trades,
    product=PRODUCT,
    day=DAY,
    focus_traders=FOCUS_TRADERS,
    min_qty=MIN_QTY,
)
plt.show()

if PRODUCT in ANCHORS:
    anchor_table = anchor_response_table(prices, PRODUCT, horizon=HORIZON, day=DAY)
    display(Markdown("### anchor response"))
    display(anchor_table.round(3))
    fig, _ = plot_bucket_response(anchor_table, f"{PRODUCT} | anchor response | day {DAY} | h={HORIZON}")
    plt.show()

imbalance_table = signal_response_table(prices, PRODUCT, "imbalance", horizon=HORIZON, bins=7, day=DAY)
display(Markdown("### imbalance response"))
display(imbalance_table.round(3))
fig, _ = plot_bucket_response(imbalance_table, f"{PRODUCT} | imbalance response | day {DAY} | h={HORIZON}")
plt.show()

buyer_table = counterparty_markout_table(trades, symbols=[PRODUCT], party="buyer", min_events=3, by_day=True)
display(Markdown("### day-level buyer markout"))
display(buyer_table[buyer_table["day"] == DAY].sort_values(f"m{HORIZON}", ascending=False).round(3))

pair_table = pair_markout_table(trades, PRODUCT, min_events=2, by_day=True)
display(Markdown("### day-level pair flow"))
display(pair_table[pair_table["day"] == DAY].sort_values(f"buyer_m{HORIZON}", ascending=False).round(3))
"""
    ),
]


notebook = nbf.v4.new_notebook()
notebook["cells"] = cells
notebook["metadata"] = {
    "kernelspec": {
        "display_name": "Python 3",
        "language": "python",
        "name": "python3",
    },
    "language_info": {
        "name": "python",
        "version": "3.13",
    },
}

NOTEBOOK_PATH.write_text(nbf.writes(notebook), encoding="utf-8")
print(f"Wrote {NOTEBOOK_PATH}")
