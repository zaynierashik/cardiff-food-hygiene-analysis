"""reusable Plotly chart builders."""

import pandas as pd
import plotly.express as px
import plotly.graph_objects as go

from .data import RATING_ORDER

RATING_COLOURS = {
    "0": "#7f1d1d", "1": "#dc2626", "2": "#f97316", "3": "#eab308", "4": "#16a34a", "5": "#166534", "Awaiting inspection": "#6b7280", "Exempt": "#64748b",
}

def rating_chart(df: pd.DataFrame, title: str = "food hygiene rating distribution") -> go.Figure:
    counts = (
        df["rating_label"].value_counts()
        .reindex(RATING_ORDER, fill_value=0)
        .rename_axis("Rating")
        .reset_index(name="Businesses")
    )

    figure = px.bar(
        counts, x="Rating", y="Businesses", color="Rating", title=title,
        color_discrete_map=RATING_COLOURS, category_orders={"Rating": RATING_ORDER},
    )

    return figure.update_layout(showlegend=False)
