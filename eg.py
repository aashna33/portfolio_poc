# inspect_client3.py
import pandas as pd

df_holdings = pd.read_csv("portfolioss.csv")
df_out = pd.read_csv("portfolios_agent_output.csv")

cid = 3

print("=== Agent summary row ===")
print(df_out[df_out.client_id == cid].T)

print("\n=== Holdings for client_id 3 (all rows) ===")
client_holdings = df_holdings[df_holdings.client_id == cid].sort_values("market_value", ascending=False)
print(client_holdings.to_string(index=False))

# Recompute allocations to show step-by-step
total = client_holdings.market_value.sum()
print(f"\nComputed total_value = {total:,.2f}")
client_holdings = client_holdings.copy()
client_holdings['alloc_pct'] = client_holdings.market_value / total
print("\nTop holdings with allocation percent:")
print(client_holdings[['ticker','asset_class','market_value','alloc_pct']].head(10).to_string(index=False))

# Show aggregated by asset class
class_sums = client_holdings.groupby("asset_class").market_value.sum().reset_index()
class_sums['pct'] = class_sums.market_value / total
print("\nAllocation by asset class:")
print(class_sums.to_string(index=False))
