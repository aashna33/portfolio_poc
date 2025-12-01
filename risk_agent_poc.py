# risk_agent_poc.py
"""
Risk Agent PoC
- Reads holdings (portfolios.csv fallback: portfolioss.csv)
- Simulates daily returns per ticker (252 days)
- Computes portfolio daily returns using holding weights
- Outputs per-client volatility (ann.) and 95% VaR (historical)
- Produces risk_agent_output.csv with action_risk, score_risk, confidence_risk, explanation_risk
"""

import pandas as pd
import numpy as np
import os
import json

# --- CONFIG (tweak for demo) ---
DAYS = 252  # trading days
SEED = 42
np.random.seed(SEED)

# volatility assumptions by asset class (daily sigma)
VOL_BY_CLASS = {
    "Equity": 0.02,
    "Debt": 0.005,
    "Cash": 0.0005,
    "Alternatives": 0.01
}

# thresholds for simple rule (annualized vol threshold)
VOL_THRESHOLD = 0.25  # 25% annual vol threshold -> suggest reduce
VAR_THRESHOLD = -0.08 # -8% 95% VaR -> strong signal

# file detection
candidates = ["portfolios.csv", "portfolioss.csv", "holdings.csv"]
hold_file = next((f for f in candidates if os.path.exists(f)), None)
if not hold_file:
    raise FileNotFoundError("No holdings CSV found. Create portfolios.csv in the working folder.")

df_hold = pd.read_csv(hold_file)

# minimal required columns check
required = {"client_id", "ticker", "asset_class", "market_value"}
if not required.issubset(set(df_hold.columns)):
    raise ValueError(f"Holdings file must contain columns: {required}. Found: {df_hold.columns.tolist()}")

# compute per-client totals and weights
df_hold = df_hold.copy()
totals = df_hold.groupby("client_id").market_value.sum().rename("total_value").reset_index()
df = df_hold.merge(totals, on="client_id")
df["weight"] = df["market_value"] / df["total_value"]

# unique tickers list
tickers = df["ticker"].unique().tolist()

# map asset class per ticker (pick most frequent if duplicates)
ticker_class = df.groupby("ticker").asset_class.agg(lambda x: x.mode()[0]).to_dict()

# simulate daily returns per ticker
returns = {}
for t in tickers:
    cl = ticker_class.get(t, "Equity")
    sigma = VOL_BY_CLASS.get(cl, 0.02)
    mu = 0.0002  # small daily drift
    # generate normal daily returns
    r = np.random.normal(loc=mu, scale=sigma, size=DAYS)
    returns[t] = r

# Now compute per-client portfolio daily returns
clients = df["client_id"].unique().tolist()
rows = []
for cid in clients:
    client_hold = df[df.client_id == cid]
    # build weighted sum of returns
    # create matrix T x days multiply by weights
    port_daily = np.zeros(DAYS)
    for _, r in client_hold.iterrows():
        t = r.ticker
        w = r.weight
        port_daily += w * returns[t]
    # compute metrics
    ann_vol = np.std(port_daily, ddof=1) * np.sqrt(252)  # annualized volatility
    # historical VaR 95% (negative number)
    var95 = np.quantile(port_daily, 0.05)
    # simple scoring: higher vol and lower var -> stronger risk signal
    # normalize later across clients
    rows.append({
        "client_id": int(cid),
        "volatility": float(ann_vol),
        "var95": float(var95),
        "sample_mean_return": float(np.mean(port_daily))
    })

risk_df = pd.DataFrame(rows)

# Normalize score_risk: map volatility & var to single 0-1 score (higher -> more risk)
# we compute a combined metric: z = normalized(volatility) + normalized(-var95)
if len(risk_df) == 0:
    raise ValueError("No clients found in holdings file.")

# simple min-max normalisation
def normalize(series):
    if series.max() - series.min() < 1e-9:
        return np.zeros(len(series))
    return (series - series.min()) / (series.max() - series.min())

risk_df["vol_norm"] = normalize(risk_df["volatility"])
risk_df["negvar_norm"] = normalize(-risk_df["var95"])  # since var is negative, -var is positive when bad
# combined score (0-1)
risk_df["score_risk"] = (risk_df["vol_norm"] + risk_df["negvar_norm"]) / 2.0
# set confidence (higher when extreme)
risk_df["confidence_risk"] = (risk_df["score_risk"] * 0.6 + 0.4)  # between 0.4 and 1.0 baseline

# decide action_risk heuristics
def decide_action(vol, var):
    # If volatility extremely high or VaR worse than threshold -> reduce
    if vol > VOL_THRESHOLD or var < VAR_THRESHOLD:
        return "reduce_equity"
    # If vol very low and var mild -> maybe increase or hold
    if vol < 0.08 and var > -0.01:
        return "increase_equity"
    return "hold"

risk_df["action_risk"] = risk_df.apply(lambda r: decide_action(r.volatility, r.var95), axis=1)

# explanation text
risk_df["explanation_risk"] = risk_df.apply(
    lambda r: f"Vol={r.volatility:.2%}, VaR95={r.var95:.2%} → action={r.action_risk}", axis=1
)

# select output columns
out = risk_df[[
    "client_id", "volatility", "var95", "action_risk", "score_risk", "confidence_risk", "explanation_risk"
]]

out.to_csv("risk_agent_output.csv", index=False)
print("Risk Agent done — output written to risk_agent_output.csv")
print(out.head().to_string(index=False))
