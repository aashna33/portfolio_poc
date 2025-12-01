# demo_runner.py
"""
Demo runner:
- Optionally runs risk_agent_poc.py and fusion_poc.py if present
- Loads outputs and prints compact explanation for one client
"""

import subprocess
import os
import pandas as pd
import json

INSPECT_CID = 3  # change to whichever client you want to inspect

# helper to run a script if exists
def run_if_exists(script):
    if os.path.exists(script):
        print(f"\nRunning {script} ...")
        subprocess.run(["python", script], check=True)
    else:
        print(f"{script} not found; skipping (expected if you already ran it).")

# Run the risk agent and fusion (portfolio agent assumed already executed)
run_if_exists("risk_agent_poc.py")
run_if_exists("fusion_poc.py")

# load outputs (with fallbacks)
pa_candidates = ["portfolio_agent_output.csv", "portfolios_agent_output.csv", "portfolio_output.csv"]
pa_file = next((f for f in pa_candidates if os.path.exists(f)), None)
if not pa_file:
    raise FileNotFoundError("portfolio_agent_output.csv not found. Run your portfolio agent PoC first.")

for f in ["risk_agent_output.csv", "fusion_output.csv", pa_file]:
    if not os.path.exists(f):
        raise FileNotFoundError(f"Required file missing: {f}")

pa = pd.read_csv(pa_file)
ra = pd.read_csv("risk_agent_output.csv")
fu = pd.read_csv("fusion_output.csv")

# inspect specific client
cid = INSPECT_CID
print(f"\n--- INSPECTION for client_id = {cid} ---\n")
row_pa = pa[pa.client_id == cid]
row_ra = ra[ra.client_id == cid]
row_fu = fu[fu.client_id == cid]

print("Portfolio Agent output:")
if not row_pa.empty:
    print(row_pa.T.to_string())
else:
    print("No portfolio agent row for this client.")

print("\nRisk Agent output:")
if not row_ra.empty:
    print(row_ra.T.to_string())
else:
    print("No risk agent row for this client.")

print("\nFusion Agent output:")
if not row_fu.empty:
    print(row_fu.T.to_string())
else:
    print("No fusion row for this client.")

# Optional: show the raw holdings for this client if holdings file exists
hold_candidates = ["portfolios.csv", "portfolioss.csv", "holdings.csv"]
hold_file = next((f for f in hold_candidates if os.path.exists(f)), None)
if hold_file:
    df_hold = pd.read_csv(hold_file)
    client_hold = df_hold[df_hold.client_id == cid].sort_values("market_value", ascending=False)
    print("\nTop holdings (by market_value):")
    if not client_hold.empty:
        print(client_hold.to_string(index=False))
    else:
        print("No holdings rows found for this client.")
else:
    print("\nNo holdings file found to display holdings table.")



