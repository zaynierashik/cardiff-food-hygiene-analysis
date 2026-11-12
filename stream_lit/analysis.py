"""small analytical helpers used by dashboard pages."""

import pandas as pd

from .data import rated

def safe_percent(numerator: float, denominator: float) -> float:
    return numerator / denominator * 100 if denominator else 0.0

def interpretation(df: pd.DataFrame, minimum: int = 20) -> str:
    rated_df = rated(df)
    if rated_df.empty:
        return "There are no numerical ratings in the current selection."
    
    high = int(rated_df["rating"].isin([4, 5]).sum())
    low = int(rated_df["rating"].isin([0, 1, 2]).sum())

    text = (
        f"Among {len(rated_df):,} numerical ratings, "
        f"{safe_percent(high, len(rated_df)):.1f}% are 4 or 5 and "
        f"{safe_percent(low, len(rated_df)):.1f}% are 0-2."
    )

    groups = df.groupby("locality").agg(
        n=("rating", "count"),
        low=("rating", lambda values: values.isin([0, 1, 2]).sum()),
    )

    groups = groups[groups["n"] >= minimum]
    if not groups.empty:
        worst = groups.assign(rate=groups["low"] / groups["n"]).sort_values("rate").index[-1]
        text += f" The highest low-rating share among localities with at least {minimum} rated businesses is {worst}."
    
    return text