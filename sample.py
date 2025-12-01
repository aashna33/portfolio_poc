import pandas as pd
for f in ["portfolios.csv","portfolioss.csv","holdings.csv"]:
    try:
        df = pd.read_csv(f)
        print(f"\n=== {f} ===")
        print("Columns:", df.columns.tolist())
        print("Rows:", len(df))
        print(df.head(3).to_string(index=False))
    except FileNotFoundError:
        pass
