# app.py
import streamlit as st
import pandas as pd
import subprocess
import os
import time
from pathlib import Path

st.set_page_config(page_title="Portfolio Agent PoC (Streamlit)", layout="wide")

def find_file(candidates):
    for f in candidates:
        if Path(f).exists():
            return f
    return None

def run_script(cmd):

    try:
        proc = subprocess.run(cmd, capture_output=True, text=True, check=False)
        out = proc.stdout + ("\nSTDERR:\n" + proc.stderr if proc.stderr else "")
        ok = proc.returncode == 0
        return ok, out
    except Exception as e:
        return False, str(e)

def load_csv_if_exists(path):
    return pd.read_csv(path) if Path(path).exists() else pd.DataFrame()

hold_file = find_file(["portfolios.csv", "portfolioss.csv", "holdings.csv"])
pa_file = find_file([
    "portfolio_agent_output.csv",
    "portfolios_agent_output.csv",
    "portfolio_agent_output.csv",
    "portfolios_agent_output.csv"
])
risk_file = "risk_agent_output.csv"
fusion_file = "fusion_output.csv"

st.title("AI-Driven Multi-Agent Portfolio Intelligence System")
st.caption("A Proof-of-Concept demonstrating Portfolio Analysis, Risk Monitoring, and Agentic Fusion Decisions")


if not hold_file:
    st.error("No holdings file found. Add `portfolios.csv` or `portfolioss.csv` to the folder and refresh.")
    st.stop()

st.sidebar.header("Controls")
cid_options = sorted(pd.read_csv(hold_file).client_id.unique().tolist())
selected_cid = st.sidebar.selectbox("Inspect client_id:", cid_options, index=0)
do_run_risk = st.sidebar.button("Run Risk Agent")
do_run_fusion = st.sidebar.button("Run Fusion Agent")
do_run_all = st.sidebar.button("Run All (Risk -> Fusion)")
auto_refresh = st.sidebar.checkbox("Auto-refresh outputs after run", value=True)
download_csvs = st.sidebar.checkbox("Show CSV download links", value=True)
recompute_demo = st.sidebar.button("Refresh displayed data")

if do_run_risk or do_run_all:
    st.sidebar.write("Running `risk_agent_poc.py` ...")
    ok, out = run_script(["python", "risk_agent_poc.py"])
    if ok:
        st.sidebar.success("Risk agent finished.")
    else:
        st.sidebar.error("Risk agent failed. See log below.")
    st.sidebar.code(out[:4000])

if do_run_fusion or do_run_all:
    
    if do_run_all and not (Path(risk_file).exists()):
        st.sidebar.info("Running risk agent first (required by fusion)...")
        run_script(["python", "risk_agent_poc.py"])
    st.sidebar.write("Running `fusion_poc.py` ...")
    ok, out = run_script(["python", "fusion_poc.py"])
    if ok:
        st.sidebar.success("Fusion agent finished.")
    else:
        st.sidebar.error("Fusion agent failed. See log below.")
    st.sidebar.code(out[:4000])

if do_run_all and auto_refresh:
    time.sleep(0.6)

hold_df = load_csv_if_exists(hold_file)
pa_df = load_csv_if_exists(pa_file) if pa_file else pd.DataFrame()
risk_df = load_csv_if_exists(risk_file)
fusion_df = load_csv_if_exists(fusion_file)


st.header(f"Inspect client_id: {selected_cid}")

c1, c2 = st.columns([2, 3])

with c1:
    st.subheader("Top holdings (by market_value)")
    client_hold = hold_df[hold_df.client_id == selected_cid].sort_values("market_value", ascending=False)
    if client_hold.empty:
        st.info(f"No holdings rows for client {selected_cid}.")
    else:
        st.dataframe(client_hold.reset_index(drop=True).head(20))

    st.write("Download holdings for this client:")
    st.download_button(
        label="Download holdings CSV (client)",
        data=client_hold.to_csv(index=False),
        file_name=f"holdings_client_{selected_cid}.csv",
        mime="text/csv"
    )

with c2:
    st.subheader("Portfolio Agent summary")
    if not pa_df.empty and selected_cid in pa_df.client_id.values:
        row = pa_df[pa_df.client_id == selected_cid].iloc[0].to_dict()
       
        st.write(f"Total value: **{row.get('total_value',0):,.2f}**")
        st.write(f"Equity %: **{row.get('equity_pct',0):.2%}** &nbsp;&nbsp; Debt %: **{row.get('debt_pct',0):.2%}**")
        st.write(f"Alt %: **{row.get('alt_pct',0):.2%}** &nbsp;&nbsp; Cash %: **{row.get('cash_pct',0):.2%}**")
        st.write(f"Max holding %: **{row.get('max_holding_pct',0):.2%}**")
        st.write(f"HHI (concentration): **{row.get('hhi',0):.3f}**")
        st.write(f"Overweight flag: **{row.get('overweight', False)}**")
        st.write(f"Concentration flag: **{row.get('concentration_flag', False)}**")
        st.write(f"Target equity (rule): **{row.get('target_equity', '')}**")
    else:
        st.info("No portfolio agent output found for this client. Run the portfolio agent offline or ensure portfolio_agent_output.csv exists.")

st.markdown("---")

st.subheader("Risk Agent output")
if risk_df.empty:
    st.info("No risk_agent_output.csv found. Run 'Run Risk Agent' from sidebar.")
else:
    if selected_cid in risk_df.client_id.values:
        r = risk_df[risk_df.client_id == selected_cid].iloc[0]
        st.write(f"Annualized volatility: **{r.volatility:.2%}**")
        st.write(f"VaR95 (daily quantile): **{r.var95:.2%}**")
        st.write(f"Risk action (heuristic): **{r.action_risk}**")
        st.write(f"Score_risk: **{r.score_risk:.3f}**  | Confidence: **{r.confidence_risk:.3f}**")
        st.write("Explanation:")
        st.code(r.explanation_risk)
    else:
        st.info("No risk row for this client (maybe run risk agent?).")


st.subheader("Fusion Agent output")
if fusion_df.empty:
    st.info("No fusion_output.csv found. Run 'Run Fusion Agent' from sidebar.")
else:
    if selected_cid in fusion_df.client_id.values:
        f = fusion_df[fusion_df.client_id == selected_cid].iloc[0]
        st.write(f"Final action: **{f.final_action}**")
        st.write(f"Final score: **{f.final_score:.3f}**  | Final confidence: **{f.final_confidence:.3f}**")
        st.write(f"Human review flagged: **{f.human_review}**")
        st.write("Fusion explanation:")
        st.code(f.explanation)
    else:
        st.info("No fusion row for this client (maybe run fusion agent?).")

st.markdown("---")

st.header("Full tables (optional)")

if st.checkbox("Show holdings table (all)"):
    st.dataframe(hold_df)

if st.checkbox("Show portfolio agent output (all)"):
    if pa_df.empty:
        st.info("No portfolio agent output file found.")
    else:
        st.dataframe(pa_df)

if st.checkbox("Show risk agent output (all)"):
    if risk_df.empty:
        st.info("No risk agent output file found.")
    else:
        st.dataframe(risk_df)

if st.checkbox("Show fusion output (all)"):
    if fusion_df.empty:
        st.info("No fusion output file found.")
    else:
        st.dataframe(fusion_df)

if download_csvs:
    st.sidebar.markdown("---")
    st.sidebar.subheader("Download CSVs")
    def add_dl(label, df):
        if df.empty:
            st.sidebar.info(f"{label}: not found")
        else:
            st.sidebar.download_button(label=f"Download {label}",
                                      data=df.to_csv(index=False),
                                      file_name=f"{label}.csv",
                                      mime="text/csv")
    add_dl("holdings", hold_df)
    add_dl("portfolio_agent_output", pa_df)
    add_dl("risk_agent_output", risk_df)
    add_dl("fusion_output", fusion_df)


