from __future__ import annotations

import argparse
import json
from dataclasses import dataclass
from pathlib import Path

import numpy as np
import pandas as pd


ROUND3_DIR = (Path(__file__).resolve().parent / '.')
DATA_DIR = ROUND3_DIR / "ROUND_3_Data"
DAYS = (0, 1, 2)


@dataclass
class FoldMetrics:
    day: int
    corr: float
    sign_acc: float
    top_decile_edge: float


def load_day(day: int) -> pd.DataFrame:
    df = pd.read_csv(DATA_DIR / f"prices_round_3_day_{day}.csv", sep=";")
    ve = df[df["product"] == "VELVETFRUIT_EXTRACT"].sort_values("timestamp").reset_index(drop=True)
    hy = df[df["product"] == "HYDROGEL_PACK"].sort_values("timestamp").reset_index(drop=True)
    v4000 = df[df["product"] == "VEV_4000"].sort_values("timestamp").reset_index(drop=True)

    out = pd.DataFrame(
        {
            "timestamp": ve["timestamp"].to_numpy(),
            "ve_mid": ve["mid_price"].to_numpy(),
            "hy_mid": hy["mid_price"].to_numpy(),
            "v4000_mid": v4000["mid_price"].to_numpy(),
        }
    )
    for prefix, src in (("ve", ve), ("hy", hy)):
        for col in (
            "bid_volume_1",
            "ask_volume_1",
            "bid_volume_2",
            "ask_volume_2",
            "bid_volume_3",
            "ask_volume_3",
        ):
            out[f"{prefix}_{col}"] = src[col].fillna(0).to_numpy()
        out[f"{prefix}_bid_price_1"] = src["bid_price_1"].ffill().fillna(src["mid_price"]).to_numpy()
        out[f"{prefix}_ask_price_1"] = src["ask_price_1"].ffill().fillna(src["mid_price"]).to_numpy()
        out[f"{prefix}_bid_price_2"] = src["bid_price_2"].fillna(src["bid_price_1"]).fillna(src["mid_price"]).to_numpy()
        out[f"{prefix}_ask_price_2"] = src["ask_price_2"].fillna(src["ask_price_1"]).fillna(src["mid_price"]).to_numpy()
    return out


def _imbalance(bid: pd.Series, ask: pd.Series) -> np.ndarray:
    denom = bid + ask
    return np.where(denom > 0, (bid - ask) / denom, 0.0)


def build_features(df: pd.DataFrame, horizon: int, feature_mode: str = "default") -> tuple[np.ndarray, np.ndarray, list[str]]:
    out = df.copy()
    out["ve_ret1"] = out["ve_mid"].diff().fillna(0.0)
    out["ve_ret2"] = (out["ve_mid"] - out["ve_mid"].shift(2)).fillna(0.0) / 2.0
    out["ve_ret4"] = (out["ve_mid"] - out["ve_mid"].shift(4)).fillna(0.0) / 4.0
    out["hy_ret1"] = out["hy_mid"].diff().fillna(0.0)

    for target_col, source_col in (("ve_ret_ema", "ve_ret1"), ("hy_ret_ema", "hy_ret1")):
        ema = 0.0
        values = []
        for value in out[source_col]:
            ema = 0.8 * ema + 0.2 * value
            values.append(ema)
        out[target_col] = values

    out["ve_imb1"] = _imbalance(out["ve_bid_volume_1"], out["ve_ask_volume_1"])
    out["ve_imb3"] = _imbalance(
        out["ve_bid_volume_1"] + out["ve_bid_volume_2"] + out["ve_bid_volume_3"],
        out["ve_ask_volume_1"] + out["ve_ask_volume_2"] + out["ve_ask_volume_3"],
    )
    out["hy_imb1"] = _imbalance(out["hy_bid_volume_1"], out["hy_ask_volume_1"])
    out["ve_gap"] = (out["ve_ask_price_2"] - out["ve_ask_price_1"]) - (out["ve_bid_price_1"] - out["ve_bid_price_2"])
    out["disloc4000"] = out["v4000_mid"] + 4000.0 - out["ve_mid"]
    out["ve_anchor_dev"] = out["ve_mid"] - 5250.0
    out["target"] = out["ve_mid"].shift(-horizon) - out["ve_mid"]

    out = out.iloc[:-horizon].reset_index(drop=True)
    if feature_mode == "trader":
        weights = [1.0, 0.65, 0.4]
        ve_bid_w = out["ve_bid_volume_1"] * weights[0] + out["ve_bid_volume_2"] * weights[1] + out["ve_bid_volume_3"] * weights[2]
        ve_ask_w = out["ve_ask_volume_1"] * weights[0] + out["ve_ask_volume_2"] * weights[1] + out["ve_ask_volume_3"] * weights[2]
        hy_bid_w = out["hy_bid_volume_1"] * weights[0] + out["hy_bid_volume_2"] * weights[1] + out["hy_bid_volume_3"] * weights[2]
        hy_ask_w = out["hy_ask_volume_1"] * weights[0] + out["hy_ask_volume_2"] * weights[1] + out["hy_ask_volume_3"] * weights[2]
        out["ve_weighted_imb"] = _imbalance(ve_bid_w, ve_ask_w)
        out["hy_weighted_imb"] = _imbalance(hy_bid_w, hy_ask_w)
        out["ve_gap_asym"] = np.clip(out["ve_gap"], -3.0, 3.0)
        out["hy_gap_asym"] = np.clip(
            (out["hy_ask_price_2"] - out["hy_ask_price_1"]) - (out["hy_bid_price_1"] - out["hy_bid_price_2"]),
            -3.0,
            3.0,
        )
        features = [
            "ve_ret1",
            "ve_ret_ema",
            "ve_weighted_imb",
            "ve_gap_asym",
            "hy_ret1",
            "hy_ret_ema",
            "hy_weighted_imb",
            "hy_gap_asym",
            "disloc4000",
            "ve_anchor_dev",
        ]
    elif feature_mode == "runtime":
        features = [
            "ve_ret1",
            "ve_ret_ema",
            "ve_imb1",
            "ve_imb3",
            "ve_gap",
            "hy_ret1",
            "hy_ret_ema",
            "hy_imb1",
            "disloc4000",
            "ve_anchor_dev",
        ]
    else:
        features = [
            "ve_ret1",
            "ve_ret2",
            "ve_ret4",
            "ve_ret_ema",
            "ve_imb1",
            "ve_imb3",
            "ve_gap",
            "hy_ret1",
            "hy_ret_ema",
            "hy_imb1",
            "disloc4000",
            "ve_anchor_dev",
        ]
    return out[features].to_numpy(float), out["target"].to_numpy(float), features


class EchoStateModel:
    def __init__(self, n_inputs: int, hidden: int, seed: int, input_scale: float, spectral_radius: float) -> None:
        rng = np.random.default_rng(seed)
        self.win = rng.normal(scale=input_scale, size=(hidden, n_inputs))
        w = rng.normal(scale=0.35, size=(hidden, hidden))
        eig = np.max(np.abs(np.linalg.eigvals(w)))
        self.w = w * (spectral_radius / max(1e-6, eig))
        self.b = rng.normal(scale=0.03, size=hidden)
        self.hidden = hidden
        self.beta: np.ndarray | None = None

    def states(self, x: np.ndarray) -> np.ndarray:
        h = np.zeros(self.hidden)
        out = []
        for row in x:
            h = np.tanh(self.w @ h + self.win @ row + self.b)
            out.append(h.copy())
        return np.asarray(out)

    def fit(self, x_days: list[np.ndarray], y_days: list[np.ndarray], ridge: float = 5.0, washout: int = 20) -> None:
        hs = []
        ys = []
        for x, y in zip(x_days, y_days):
            s = self.states(x)
            hs.append(np.hstack([s, np.ones((len(s), 1))])[washout:])
            ys.append(y[washout:])
        h_all = np.vstack(hs)
        y_all = np.concatenate(ys)
        self.beta = np.linalg.solve(h_all.T @ h_all + ridge * np.eye(h_all.shape[1]), h_all.T @ y_all)

    def predict(self, x: np.ndarray) -> np.ndarray:
        assert self.beta is not None
        s = self.states(x)
        h = np.hstack([s, np.ones((len(s), 1))])
        return h @ self.beta


def metrics(pred: np.ndarray, actual: np.ndarray) -> FoldMetrics:
    corr = float(np.corrcoef(pred, actual)[0, 1])
    sign_acc = float(((pred > 0) == (actual > 0)).mean())
    q = float(np.quantile(np.abs(pred), 0.9))
    mask = np.abs(pred) >= q
    top_edge = float(np.mean(np.sign(pred[mask]) * actual[mask]))
    return FoldMetrics(day=-1, corr=corr, sign_acc=sign_acc, top_decile_edge=top_edge)


def fit_linear(train_x: np.ndarray, train_y: np.ndarray, ridge: float = 5.0) -> np.ndarray:
    xb = np.hstack([train_x, np.ones((len(train_x), 1))])
    return np.linalg.solve(xb.T @ xb + ridge * np.eye(xb.shape[1]), xb.T @ train_y)


def predict_linear(beta: np.ndarray, x: np.ndarray) -> np.ndarray:
    xb = np.hstack([x, np.ones((len(x), 1))])
    return xb @ beta


def normalize(train_x: np.ndarray, x: np.ndarray) -> tuple[np.ndarray, np.ndarray, np.ndarray]:
    mu = train_x.mean(axis=0)
    sd = train_x.std(axis=0) + 1e-6
    return np.clip((train_x - mu) / sd, -5.0, 5.0), np.clip((x - mu) / sd, -5.0, 5.0), np.stack([mu, sd])


def lodo_summary(horizon: int, hidden: int, input_scale: float, spectral_radius: float, seed: int, feature_mode: str = "default") -> dict:
    dataset = {day: build_features(load_day(day), horizon, feature_mode=feature_mode) for day in DAYS}
    esn_rows = []
    lin_rows = []
    for test_day in DAYS:
        train_days = [day for day in DAYS if day != test_day]
        train_x_raw = np.vstack([dataset[day][0] for day in train_days])
        train_y = np.concatenate([dataset[day][1] for day in train_days])
        train_x, test_x, norm = normalize(train_x_raw, dataset[test_day][0])
        mu, sd = norm
        train_x_days = [np.clip((dataset[day][0] - mu) / sd, -5.0, 5.0) for day in train_days]
        train_y_days = [dataset[day][1] for day in train_days]
        test_y = dataset[test_day][1]

        esn = EchoStateModel(train_x.shape[1], hidden, seed, input_scale, spectral_radius)
        esn.fit(train_x_days, train_y_days)
        row = metrics(esn.predict(test_x), test_y)
        row.day = test_day
        esn_rows.append(row)

        beta = fit_linear(train_x, train_y)
        row = metrics(predict_linear(beta, test_x), test_y)
        row.day = test_day
        lin_rows.append(row)

    def avg(rows: list[FoldMetrics]) -> dict:
        return {
            "corr": float(np.mean([r.corr for r in rows])),
            "sign_acc": float(np.mean([r.sign_acc for r in rows])),
            "top_decile_edge": float(np.mean([r.top_decile_edge for r in rows])),
            "folds": [r.__dict__ for r in rows],
        }

    return {"esn": avg(esn_rows), "linear": avg(lin_rows), "horizon": horizon, "feature_mode": feature_mode}


def fit_full_export(horizon: int, hidden: int, input_scale: float, spectral_radius: float, seed: int, feature_mode: str = "default") -> dict:
    dataset = {day: build_features(load_day(day), horizon, feature_mode=feature_mode) for day in DAYS}
    train_x_raw = np.vstack([dataset[day][0] for day in DAYS])
    train_x, _, norm = normalize(train_x_raw, train_x_raw)
    mu, sd = norm
    x_days = [np.clip((dataset[day][0] - mu) / sd, -5.0, 5.0) for day in DAYS]
    y_days = [dataset[day][1] for day in DAYS]
    features = dataset[0][2]

    model = EchoStateModel(train_x.shape[1], hidden, seed, input_scale, spectral_radius)
    model.fit(x_days, y_days)
    assert model.beta is not None
    return {
        "features": features,
        "mu": mu.tolist(),
        "sd": sd.tolist(),
        "win": model.win.tolist(),
        "w": model.w.tolist(),
        "b": model.b.tolist(),
        "beta": model.beta.tolist(),
        "horizon": horizon,
        "hidden": hidden,
        "input_scale": input_scale,
        "spectral_radius": spectral_radius,
        "seed": seed,
        "feature_mode": feature_mode,
    }


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--horizon", type=int, default=10)
    parser.add_argument("--hidden", type=int, default=8)
    parser.add_argument("--input-scale", type=float, default=0.45)
    parser.add_argument("--spectral-radius", type=float, default=0.85)
    parser.add_argument("--seed", type=int, default=11)
    parser.add_argument("--feature-mode", choices=["default", "runtime", "trader"], default="default")
    parser.add_argument("--export-json", type=Path)
    args = parser.parse_args()

    summary = lodo_summary(args.horizon, args.hidden, args.input_scale, args.spectral_radius, args.seed, feature_mode=args.feature_mode)
    print(json.dumps(summary, indent=2))
    if args.export_json:
        payload = fit_full_export(args.horizon, args.hidden, args.input_scale, args.spectral_radius, args.seed, feature_mode=args.feature_mode)
        args.export_json.write_text(json.dumps(payload, indent=2))
        print(f"exported {args.export_json}")


if __name__ == "__main__":
    main()
