"""Translate a visitor's priorities into comparable county scores."""
import pandas as pd

FACTORS = {
    "rent_2026_09": ("Monthly rent ($)", "lower", "Zillow Observed Rent Index", "September 2026"),
    "Unemployment_rate_2023": ("Unemployment (%)", "lower", "USDA ERS County-Level Data", "2023"),
    "Median_Household_Income_2022": ("Household income ($/year)", "higher", "USDA ERS County-Level Data", "2022"),
    "price_growth": ("Home-price change (%)", "lower", "FHFA all-transactions county HPI", "2024 to 2025"),
}

def score(counties, priorities):
    weights = pd.Series(priorities, index=FACTORS, dtype=float)
    if weights.sum() == 0:
        raise ValueError("Give at least one priority a weight above zero.")
    weights /= weights.sum()
    active = weights[weights > 0].index
    ranked = counties.dropna(subset=active).copy()
    ranked["Fit (0–100)"] = 0.0
    for col in active:
        # Orient all factors so a larger value is more desirable.
        values = ranked[col].round(8)
        if FACTORS[col][1] == "lower":
            values = -values
        ranks = values.rank(method="average")
        points = 100*(ranks-1)/(len(ranks)-1) if len(ranks)>1 else pd.Series(50.,index=ranks.index)
        ranked["Fit (0–100)"] += weights[col]*points
        ranked[FACTORS[col][0]+" · points"] = weights[col]*points
    return ranked.sort_values(["Fit (0–100)","GEOID"],ascending=[False,True]), weights
