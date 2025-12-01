import pandas as pd
o = pd.read_csv("portfolio_agent_output.csv")
print("Overweight:", o.overweight.sum(), "Underweight:", o.underweight.sum(), "Concentration:", o.concentration_flag.sum())
