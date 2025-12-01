# fusion_poc.py
"""
Fusion Agent PoC
- Reads portfolio_agent_output.csv (fallbacks tried) and risk_agent_output.csv
- Weights scores and confidences, picks a final action, computes confidence, and creates explanation
- Outputs fusion_output.csv
"""

import pandas as pd
import numpy as np
import os
import json

# --- CONFIG ---
W_P = 0.6  # weight for portfolio agent
W_R = 0.4  # weight for risk agent
HUMAN_REVIEW_THRESHOLD = 0.08  # if top-two action scores closer than this -> human review

# find portfolio agent output file
cands_pa = ["portfolio_agent_output.csv", "portfolios_agent_output.csv", "portfolio_output.csv"]
pa_file = next((f for f in cands_pa if os.path.exists(f)), None)
if not pa_file:
    raise FileNotFoundError("portfolio_agent_output.csv not found. Run portfolio agent PoC first.")

risk_file = "risk_agent_output.csv"
if not os.path.exists(risk_file):
    raise FileNotFoundError("risk_agent_output.csv not found. Run risk_agent_poc.py first.")

pa = pd.read_csv(pa_file)
ra = pd.read_csv(risk_file)

# ensure minimal columns exist in pa
if "client_id" not in pa.columns:
    raise ValueError("portfolio agent CSV must have client_id")

# normalize threat scores across the set to 0-1 if score columns exist
if "score" in pa.columns:
    pa["score_portfolio"] = pa["score"]
else:
    # compute a simple portfolio score proxy: overweight (1) + concentration (1) etc.
    def proxy_score(row):
        s = 0.0
        # try to use existing flags if available
        if "overweight" in row.index and str(row["overweight"]).lower() in ["true", "1", "t"]:
            s += 1.0
        if "concentration_flag" in row.index and str(row["concentration_flag"]).lower() in ["true", "1", "t"]:
            s += 0.8
        # fallback: use equity_pct if present
        if "equity_pct" in row.index and not pd.isna(row["equity_pct"]):
            s += float(row["equity_pct"])
        return s
    pa["score_portfolio"] = pa.apply(proxy_score, axis=1)

# set defaults for missing columns
if "action_portfolio" not in pa.columns:
    # infer action from overweight/underweight columns if present
    def infer_action_pr(row):
        if "overweight" in row.index and str(row["overweight"]).lower() in ["true", "1", "t"]:
            return "reduce_equity"
        if "underweight" in row.index and str(row["underweight"]).lower() in ["true", "1", "t"]:
            return "increase_equity"
        return "hold"
    pa["action_portfolio"] = pa.apply(infer_action_pr, axis=1)

if "confidence_portfolio" not in pa.columns:
    pa["confidence_portfolio"] = 0.8  # baseline

# ensure proper types
pa["client_id"] = pa["client_id"].astype(int)
ra["client_id"] = ra["client_id"].astype(int)

# merge
df = pa.merge(ra, on="client_id", how="left", suffixes=("_p","_r"))

# fill missing risk entries with neutral
if "score_risk" not in df.columns:
    df["score_risk"] = 0.5
if "confidence_risk" not in df.columns:
    df["confidence_risk"] = 0.7
if "action_risk" not in df.columns:
    df["action_risk"] = "hold"
if "explanation_risk" not in df.columns:
    df["explanation_risk"] = ""

# normalize scores to 0-1 across the dataset for fair combination
def normalize_series(s):
    if s.max() - s.min() < 1e-9:
        return np.ones_like(s) * 0.5
    return (s - s.min()) / (s.max() - s.min())

df["s_p_norm"] = normalize_series(df["score_portfolio"].astype(float))
df["s_r_norm"] = normalize_series(df["score_risk"].astype(float))

fusion_rows = []
for _, r in df.iterrows():
    # gather actions and compute weighted votes
    actions = {}
    a_p = r.get("action_portfolio", "hold")
    a_r = r.get("action_risk", "hold")
    s_p = float(r.get("s_p_norm", 0.5))
    c_p = float(r.get("confidence_portfolio", 0.8)) if not pd.isna(r.get("confidence_portfolio")) else 0.8
    s_r = float(r.get("s_r_norm", 0.5))
    c_r = float(r.get("confidence_risk", 0.7)) if not pd.isna(r.get("confidence_risk")) else 0.7

    actions[a_p] = actions.get(a_p, 0.0) + W_P * s_p * c_p
    actions[a_r] = actions.get(a_r, 0.0) + W_R * s_r * c_r

    # pick best action
    best_action, best_score = max(actions.items(), key=lambda x: x[1])

    # final confidence: average weighted confidences (simple)
    final_conf = min(1.0, (W_P * c_p + W_R * c_r) / (W_P + W_R))

    # human review if top-two are close
    sorted_vals = sorted(actions.values(), reverse=True)
    human_review = False
    if len(sorted_vals) > 1 and (sorted_vals[0] - sorted_vals[1]) < HUMAN_REVIEW_THRESHOLD:
        human_review = True

    explanation_lines = []
    # include portfolio explanation if present
    if "explanation_portfolio" in r.index and not pd.isna(r["explanation_portfolio"]):
        explanation_lines.append(f"PortfolioAgent: {r['explanation_portfolio']}")
    # include risk explanation
    if "explanation_risk" in r.index and not pd.isna(r["explanation_risk"]):
        explanation_lines.append(f"RiskAgent: {r['explanation_risk']}")

    explanation = " | ".join(explanation_lines) if explanation_lines else f"Combined signals: portfolio={a_p}, risk={a_r}"

    fusion_rows.append({
        "client_id": int(r.client_id),
        "final_action": best_action,
        "final_score": float(best_score),
        "final_confidence": float(final_conf),
        "human_review": bool(human_review),
        "explanation": explanation
    })

out = pd.DataFrame(fusion_rows)
out.to_csv("fusion_output.csv", index=False)
print("Fusion done — see fusion_output.csv")
print(out.head().to_string(index=False))
