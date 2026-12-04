from __future__ import annotations

import argparse
import csv
import json
from collections import defaultdict
from pathlib import Path
from statistics import mean


def parse_activity_csv(text: str) -> list[dict[str, str]]:
    lines = [line for line in text.splitlines() if line.strip()]
    reader = csv.DictReader(lines, delimiter=";")
    return list(reader)


def parse_activities_section(text: str) -> list[dict[str, str]]:
    start_marker = "Activities log:\n"
    end_marker = "\n\n\n\n\nTrade History:\n"

    if start_marker not in text or end_marker not in text:
        raise ValueError("Could not find Activities log / Trade History sections in backtest log")

    section = text.split(start_marker, 1)[1].split(end_marker, 1)[0].strip()
    return parse_activity_csv(section)


def parse_official_payload(text: str) -> tuple[list[dict[str, str]], int]:
    payload = json.loads(text)
    if "activitiesLog" not in payload or "tradeHistory" not in payload:
        raise ValueError("JSON file is not an official Prosperity submission log")

    trade_history = payload.get("tradeHistory", [])
    if isinstance(trade_history, str):
        trade_history = json.loads(trade_history)

    activities_log = str(payload.get("activitiesLog", "")).strip()
    if not activities_log:
        raise ValueError("Official log contains no activitiesLog rows")

    rows = parse_activity_csv(activities_log)
    return rows, len(trade_history)


def load_rows_and_trade_count(log_path: Path) -> tuple[list[dict[str, str]], int, str]:
    text = log_path.read_text(encoding="utf-8")
    stripped = text.lstrip()
    if stripped.startswith("{"):
        try:
            rows, trade_count = parse_official_payload(text)
            return rows, trade_count, "official"
        except Exception:
            pass
    return parse_activities_section(text), count_trades(text), "local"


def count_trades(text: str) -> int:
    return text.count('"symbol":')


def max_drawdown(values: list[float]) -> float:
    peak = None
    worst = 0.0
    for value in values:
        peak = value if peak is None else max(peak, value)
        if peak and peak != 0:
            drawdown = (value - peak) / peak
            worst = min(worst, drawdown)
    return worst


def build_summary(rows: list[dict[str, str]], trade_count: int) -> dict:
    by_timestamp: dict[int, dict[str, float]] = defaultdict(dict)
    by_day_last: dict[int, tuple[int, float]] = {}
    products: set[str] = set()

    for row in rows:
        day = int(row["day"])
        timestamp = int(row["timestamp"])
        product = row["product"]
        pnl = float(row["profit_and_loss"])
        by_timestamp[timestamp][product] = pnl
        products.add(product)

        current_total = sum(by_timestamp[timestamp].values())
        if day not in by_day_last or timestamp >= by_day_last[day][0]:
            by_day_last[day] = (timestamp, current_total)

    product_list = sorted(products)
    timestamps = sorted(by_timestamp)
    total_curve = []
    product_curves = {product: [] for product in product_list}

    for timestamp in timestamps:
        total = 0.0
        for product in product_list:
            pnl = by_timestamp[timestamp].get(product)
            if pnl is None:
                previous = product_curves[product][-1]["value"] if product_curves[product] else 0.0
                pnl = previous
            product_curves[product].append({"timestamp": timestamp, "value": pnl})
            total += pnl
        total_curve.append({"timestamp": timestamp, "value": total})

    final_timestamp = timestamps[-1]
    final_product_pnl = {product: by_timestamp[final_timestamp].get(product, 0.0) for product in product_list}
    final_total = sum(final_product_pnl.values())
    day_results = [{"day": day, "timestamp": ts, "total": total} for day, (ts, total) in sorted(by_day_last.items())]

    total_values = [point["value"] for point in total_curve]
    return {
        "products": product_list,
        "n_rows": len(rows),
        "n_timestamps": len(timestamps),
        "trade_count": trade_count,
        "final_timestamp": final_timestamp,
        "final_total": final_total,
        "final_product_pnl": final_product_pnl,
        "day_results": day_results,
        "total_curve": total_curve,
        "product_curves": product_curves,
        "max_drawdown": max_drawdown(total_values),
        "avg_total_pnl": mean(total_values) if total_values else 0.0,
    }


HTML_TEMPLATE = """<!doctype html>
<html lang=\"en\">
<head>
  <meta charset=\"utf-8\" />
  <meta name=\"viewport\" content=\"width=device-width, initial-scale=1\" />
  <title>{title}</title>
  <style>
    :root {{
      --bg: #0b1020;
      --panel: #121931;
      --panel-2: #19213d;
      --text: #e8ecf8;
      --muted: #97a3c6;
      --grid: #2a3357;
      --accent: #6ea8fe;
      --good: #41d392;
      --bad: #ff7a7a;
      --gold: #f7c948;
    }}
    * {{ box-sizing: border-box; }}
    body {{ margin: 0; font-family: Inter, ui-sans-serif, system-ui, -apple-system, sans-serif; background: var(--bg); color: var(--text); }}
    .wrap {{ max-width: 1280px; margin: 0 auto; padding: 28px; }}
    h1 {{ margin: 0 0 8px; font-size: 30px; }}
    .sub {{ color: var(--muted); margin-bottom: 24px; }}
    .cards {{ display: grid; grid-template-columns: repeat(6, minmax(0, 1fr)); gap: 12px; margin-bottom: 18px; }}
    .card {{ background: linear-gradient(180deg, var(--panel), var(--panel-2)); border: 1px solid #20284a; border-radius: 14px; padding: 16px; box-shadow: 0 8px 30px rgba(0,0,0,.18); }}
    .label {{ color: var(--muted); font-size: 12px; text-transform: uppercase; letter-spacing: .08em; margin-bottom: 6px; }}
    .value {{ font-size: 24px; font-weight: 700; }}
    .grid {{ display: grid; grid-template-columns: 2fr 1fr; gap: 16px; margin-bottom: 16px; }}
    .panel {{ background: linear-gradient(180deg, var(--panel), var(--panel-2)); border: 1px solid #20284a; border-radius: 16px; padding: 16px; box-shadow: 0 8px 30px rgba(0,0,0,.18); }}
    .panel h2 {{ margin: 0 0 12px; font-size: 18px; }}
    table {{ width: 100%; border-collapse: collapse; font-size: 14px; }}
    th, td {{ padding: 10px 8px; border-bottom: 1px solid #222b4e; text-align: left; }}
    th {{ color: var(--muted); font-weight: 600; }}
    .chart {{ width: 100%; height: 320px; background: rgba(255,255,255,0.01); border-radius: 12px; }}
    .legend {{ display: flex; flex-wrap: wrap; gap: 10px; margin-top: 10px; font-size: 13px; color: var(--muted); }}
    .dot {{ width: 10px; height: 10px; border-radius: 999px; display: inline-block; margin-right: 6px; }}
    .footer {{ color: var(--muted); font-size: 12px; margin-top: 18px; }}
    @media (max-width: 1100px) {{ .cards {{ grid-template-columns: repeat(3, minmax(0, 1fr)); }} .grid {{ grid-template-columns: 1fr; }} }}
    @media (max-width: 700px) {{ .cards {{ grid-template-columns: repeat(2, minmax(0, 1fr)); }} .wrap {{ padding: 16px; }} }}
  </style>
</head>
<body>
  <div class=\"wrap\">
    <h1>{title}</h1>
    <div class=\"sub\">Self-contained backtest dashboard generated from a prosperitybt output log.</div>

    <div class=\"cards\">
      <div class=\"card\"><div class=\"label\">Final Total PnL</div><div class=\"value\" id=\"final-total\"></div></div>
      <div class=\"card\"><div class=\"label\">Max Drawdown</div><div class=\"value\" id=\"max-dd\"></div></div>
      <div class=\"card\"><div class=\"label\">Products</div><div class=\"value\" id=\"products\"></div></div>
      <div class=\"card\"><div class=\"label\">Timestamps</div><div class=\"value\" id=\"timestamps\"></div></div>
      <div class=\"card\"><div class=\"label\">Trade Count</div><div class=\"value\" id=\"trade-count\"></div></div>
      <div class=\"card\"><div class=\"label\">Avg Total PnL</div><div class=\"value\" id=\"avg-total\"></div></div>
    </div>

    <div class=\"grid\">
      <div class=\"panel\">
        <h2>Total PnL Over Time</h2>
        <svg class=\"chart\" id=\"total-chart\"></svg>
      </div>
      <div class=\"panel\">
        <h2>Final PnL by Product</h2>
        <table>
          <thead><tr><th>Product</th><th>Final PnL</th></tr></thead>
          <tbody id=\"product-table\"></tbody>
        </table>
      </div>
    </div>

    <div class=\"grid\">
      <div class=\"panel\">
        <h2>Per-Product PnL Curves</h2>
        <svg class=\"chart\" id=\"product-chart\"></svg>
        <div class=\"legend\" id=\"legend\"></div>
      </div>
      <div class=\"panel\">
        <h2>Per-Day Results</h2>
        <table>
          <thead><tr><th>Day</th><th>Last Timestamp</th><th>Total PnL</th></tr></thead>
          <tbody id=\"day-table\"></tbody>
        </table>
      </div>
    </div>

    <div class=\"footer\">Source log: {source_log}</div>
  </div>

  <script>
    const DATA = {data_json};
    const COLORS = ['#6ea8fe', '#41d392', '#f7c948', '#ff7a7a', '#d291ff', '#6ee7f9'];

    const fmt = new Intl.NumberFormat('en-US', {{ maximumFractionDigits: 0 }});
    const money = (v) => (v < 0 ? '-' : '') + fmt.format(Math.abs(v));
    const pct = (v) => (100 * v).toFixed(1) + '%';

    document.getElementById('final-total').textContent = money(DATA.final_total);
    document.getElementById('max-dd').textContent = pct(DATA.max_drawdown);
    document.getElementById('products').textContent = DATA.products.length;
    document.getElementById('timestamps').textContent = DATA.n_timestamps;
    document.getElementById('trade-count').textContent = fmt.format(DATA.trade_count);
    document.getElementById('avg-total').textContent = money(DATA.avg_total_pnl);

    const productTable = document.getElementById('product-table');
    Object.entries(DATA.final_product_pnl).sort((a, b) => b[1] - a[1]).forEach(([product, pnl]) => {{
      const tr = document.createElement('tr');
      tr.innerHTML = `<td>${{product}}</td><td>${{money(pnl)}}</td>`;
      productTable.appendChild(tr);
    }});

    const dayTable = document.getElementById('day-table');
    DATA.day_results.forEach((row) => {{
      const tr = document.createElement('tr');
      tr.innerHTML = `<td>${{row.day}}</td><td>${{row.timestamp}}</td><td>${{money(row.total)}}</td>`;
      dayTable.appendChild(tr);
    }});

    function renderChart(svgId, seriesList) {{
      const svg = document.getElementById(svgId);
      const width = svg.clientWidth || 900;
      const height = svg.clientHeight || 320;
      const padding = 28;
      svg.setAttribute('viewBox', `0 0 ${{width}} ${{height}}`);

      const allValues = seriesList.flatMap(s => s.points.map(p => p.value));
      const minV = Math.min(...allValues);
      const maxV = Math.max(...allValues);
      const span = (maxV - minV) || 1;

      const allTimes = seriesList[0].points.map(p => p.timestamp);
      const minT = Math.min(...allTimes);
      const maxT = Math.max(...allTimes);
      const tSpan = (maxT - minT) || 1;

      const gridLines = [];
      for (let i = 0; i < 5; i++) {{
        const y = padding + (i * (height - padding * 2) / 4);
        gridLines.push(`<line x1=\"${{padding}}\" y1=\"${{y}}\" x2=\"${{width - padding}}\" y2=\"${{y}}\" stroke=\"#2a3357\" stroke-width=\"1\" />`);
      }}

      const paths = seriesList.map((series, idx) => {{
        const pts = series.points.map((p) => {{
          const x = padding + ((p.timestamp - minT) / tSpan) * (width - padding * 2);
          const y = height - padding - ((p.value - minV) / span) * (height - padding * 2);
          return `${{x.toFixed(1)}},${{y.toFixed(1)}}`;
        }}).join(' ');
        return `<polyline fill=\"none\" stroke=\"${{series.color}}\" stroke-width=\"3\" points=\"${{pts}}\" />`;
      }}).join('');

      const yLabels = [minV, minV + span * 0.25, minV + span * 0.5, minV + span * 0.75, maxV]
        .map((v, i) => {{
          const y = height - padding - (i * (height - padding * 2) / 4);
          return `<text x=\"8\" y=\"${{y + 4}}\" fill=\"#97a3c6\" font-size=\"11\">${{money(v)}}</text>`;
        }}).join('');

      svg.innerHTML = `${{gridLines.join('')}}${{paths}}${{yLabels}}`;
    }}

    renderChart('total-chart', [{{ label: 'Total', color: COLORS[0], points: DATA.total_curve }}]);

    const productSeries = DATA.products.map((product, idx) => ({{
      label: product,
      color: COLORS[idx % COLORS.length],
      points: DATA.product_curves[product],
    }}));
    renderChart('product-chart', productSeries);

    const legend = document.getElementById('legend');
    productSeries.forEach((series) => {{
      const item = document.createElement('div');
      item.innerHTML = `<span class=\"dot\" style=\"background:${{series.color}}\"></span>${{series.label}}`;
      legend.appendChild(item);
    }});
  </script>
</body>
</html>
"""


def main() -> None:
    parser = argparse.ArgumentParser(description="Build a self-contained HTML dashboard from a prosperitybt backtest log.")
    parser.add_argument("log", help="Path to a prosperitybt output log file")
    parser.add_argument("--output", "-o", help="Path to the HTML output file")
    parser.add_argument("--title", help="Optional dashboard title")
    args = parser.parse_args()

    log_path = Path(args.log).expanduser().resolve()
    if not log_path.is_file():
        raise SystemExit(f"Not a file: {log_path}")

    rows, trade_count, source_kind = load_rows_and_trade_count(log_path)
    summary = build_summary(rows, trade_count)

    output_path = Path(args.output).expanduser().resolve() if args.output else log_path.with_suffix(".dashboard.html")
    output_path.parent.mkdir(parents=True, exist_ok=True)

    label = "Official Log Dashboard" if source_kind == "official" else "Backtest Dashboard"
    title = args.title or f"{label}, {log_path.stem}"
    html = HTML_TEMPLATE.format(
        title=title,
        source_log=log_path,
        data_json=json.dumps(summary),
    )
    output_path.write_text(html, encoding="utf-8")
    print(f"Wrote dashboard to {output_path}")


if __name__ == "__main__":
    main()
