import pandas as pd
import numpy as np
import random
from datetime import date, timedelta

NUM_CLIENTS = 100           
HOLDINGS_PER_CLIENT = 10
RNG_SEED = 42
OVERWEIGHT_BUFFER = 0.10   
CONCENTRATION_THRESHOLD = 0.30
TARGET_EQUITY = {"Conservative": 0.40, "Moderate": 0.60, "Aggressive": 0.80}


random.seed(RNG_SEED)
np.random.seed(RNG_SEED)

def generate_portfolios(num_clients=NUM_CLIENTS, holdings_per_client=HOLDINGS_PER_CLIENT):
    risk_profiles = ["Conservative", "Moderate", "Aggressive"]
    
    asset_universe = [
        ("AAPL","Equity"), ("MSFT","Equity"), ("GOOG","Equity"), ("AMZN","Equity"),
        ("TBOND10Y","Debt"), ("CORP_BOND","Debt"), ("MUNI","Debt"),
        ("CASH","Cash"),
        ("GOLD","Alternatives"), ("REIT","Alternatives")
    ]
    today = date.today()
    rows = []
    for i in range(1, num_clients+1):
        client_id = i
        client_name = f"Client_{i:03d}"
        risk_profile = random.choices(risk_profiles, weights=[0.3,0.5,0.2])[0]
        snapshot_date = today - timedelta(days=random.randint(0,9))
       
        raw_values = np.random.lognormal(mean=10.5, sigma=1.0, size=holdings_per_client)
        tickers = random.choices(asset_universe, k=holdings_per_client)
        for j in range(holdings_per_client):
            ticker, asset_class = tickers[j]
            market_value = float(round(raw_values[j], 2))
            rows.append({
                "client_id": client_id,
                "client_name": client_name,
                "risk_profile": risk_profile,
                "date": snapshot_date.isoformat(),
                "ticker": ticker,
                "asset_class": asset_class,
                "market_value": market_value
            })
    df = pd.DataFrame(rows)
    df = df.sample(frac=1, random_state=RNG_SEED).reset_index(drop=True)
    df.to_csv("portfolioss.csv", index=False)
    print(f"[data] Generated portfolio.csv with {len(df)} rows ({num_clients} clients)")
    return df

def compute_metrics_for_group(df_group):
    total_value = df_group.market_value.sum()
    if total_value <= 0:
        return None
    class_sums = df_group.groupby("asset_class").market_value.sum().to_dict()
    equity_pct = class_sums.get("Equity", 0.0) / total_value
    debt_pct   = class_sums.get("Debt", 0.0) / total_value
    cash_pct   = class_sums.get("Cash", 0.0) / total_value
    alt_pct    = class_sums.get("Alternatives", 0.0) / total_value

    df_group = df_group.copy()
    df_group["alloc_pct"] = df_group.market_value / total_value
    max_holding_pct = df_group.alloc_pct.max()
    hhi = (df_group.alloc_pct ** 2).sum()

    risk_profile = df_group.risk_profile.iloc[0]
    target_equity = TARGET_EQUITY.get(risk_profile, 0.6)
    overweight = equity_pct > (target_equity + OVERWEIGHT_BUFFER)
    concentration = max_holding_pct > CONCENTRATION_THRESHOLD

    return {
        "client_id": int(df_group.client_id.iloc[0]),
        "client_name": df_group.client_name.iloc[0],
        "date": df_group.date.iloc[0],
        "risk_profile": risk_profile,
        "total_value": round(float(total_value),2),
        "equity_pct": round(float(equity_pct),4),
        "debt_pct": round(float(debt_pct),4),
        "cash_pct": round(float(cash_pct),4),
        "alt_pct": round(float(alt_pct),4),
        "max_holding_pct": round(float(max_holding_pct),4),
        "hhi": round(float(hhi),4),
        "overweight": bool(overweight),
        "concentration_flag": bool(concentration),
        "target_equity": target_equity
    }

def run_portfolio_agent(input_df=None, input_csv="portfolios.csv", output_csv="portfolios_agent_output.csv"):
    if input_df is None:
        df = pd.read_csv(input_csv)
    else:
        df = input_df
    groups = df.groupby(["client_id","date"])
    results = []
    for key, g in groups:
        res = compute_metrics_for_group(g)
        if res:
            results.append(res)
    out = pd.DataFrame(results)
    out.to_csv(output_csv, index=False)
  
    total = len(out)
    overweight_count = int(out.overweight.sum()) if total>0 else 0
    conc_count = int(out.concentration_flag.sum()) if total>0 else 0
    avg_hhi = float(out.hhi.mean()) if total>0 else 0.0
    print(f"[agent] Processed {total} client snapshots")
    print(f"[agent] Overweight snapshots: {overweight_count}")
    print(f"[agent] Concentration flags: {conc_count}")
    print(f"[agent] Average HHI (diversification): {avg_hhi:.4f}")
    print(f"[agent] Wrote results to {output_csv}")
    return out


def manual_test_cases():
    import pandas as pd
    print("\n[manual-test] Running two manual checks")
  
    g1 = pd.DataFrame([
        {"client_id":999,"client_name":"Test_Concent","risk_profile":"Moderate","date":date.today().isoformat(),"ticker":"A","asset_class":"Equity","market_value":900.0},
        {"client_id":999,"client_name":"Test_Concent","risk_profile":"Moderate","date":date.today().isoformat(),"ticker":"B","asset_class":"Debt","market_value":100.0},
    ])
    res1 = compute_metrics_for_group(g1)
    print("Test 1 (concentration) ->", res1)

    g2 = pd.DataFrame([
        {"client_id":1000,"client_name":"Test_Over","risk_profile":"Conservative","date":date.today().isoformat(),"ticker":"A","asset_class":"Equity","market_value":800.0},
        {"client_id":1000,"client_name":"Test_Over","risk_profile":"Conservative","date":date.today().isoformat(),"ticker":"B","asset_class":"Debt","market_value":200.0},
    ])
    res2 = compute_metrics_for_group(g2)
    print("Test 2 (overweight) ->", res2)


if __name__ == "__main__":
    df = generate_portfolios()
    out = run_portfolio_agent(input_df=df)
   
    flagged = out[(out.overweight==True) | (out.concentration_flag==True)]
    if len(flagged) > 0:
        print("\n[example flagged snapshots] (showing up to 10):")
        print(flagged.head(10).to_string(index=False))
    else:
        print("\n[example flagged snapshots] None found (try lowering thresholds)")

   
    manual_test_cases()
