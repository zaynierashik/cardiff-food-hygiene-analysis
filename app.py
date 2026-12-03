from pathlib import Path
from typing import Iterable

import pandas as pd
import plotly.express as px
import plotly.graph_objects as go
import streamlit as st

DATA_PATH = Path(__file__).parent / "data" / "processed" / "preprocessed_data.csv"
RATING_ORDER = ["0", "1", "2", "3", "4", "5", "Awaiting inspection", "Exempt"]
ALIASES = {
    "business_name": ["BusinessName", "Business Name"],
    "business_type": ["BusinessType", "Business Type"],
    "locality": ["LocalityDisplay", "Locality", "AddressLine2"],
    "rating": ["RatingNumeric", "RatingValue", "FoodHygieneRating"],
    "rating_date": ["RatingDate", "Rating Date"],
    "latitude": ["Geocode/Latitude", "Latitude"],
    "longitude": ["Geocode/Longitude", "Longitude"],
    "postcode": ["PostCode_Display", "PostCode", "Postcode"],
    "address": ["AddressLine1_Display", "AddressLine1", "Address"],
    "hygiene": ["Scores/Hygiene", "Hygiene"],
    "structural": ["Scores/Structural", "Structural"],
    "management": ["Scores/ConfidenceInManagement", "ConfidenceInManagement"],
}
RATING_COLOURS = {
    "0": "#7f1d1d",
    "1": "#dc2626",
    "2": "#f97316",
    "3": "#eab308",
    "4": "#16a34a",
    "5": "#166534",
    "Awaiting inspection": "#6b7280",
    "Exempt": "#64748b",
}

st.set_page_config(page_title="Cardiff Food Hygiene Analysis", page_icon="🍽️", layout="wide")
st.markdown(
    """
    <style>
        .block-container {
            padding-top: 2rem;
        }

        .stMetric {
            background: #f8fafc;
            padding: 1rem;
            border-radius: .5rem;
        }

        [data-testid="stMetricValue"] {
            font-size: 23px;
            font-weight: 500;
        }
    </style>
    """,
    unsafe_allow_html=True,
)

def find_column(df: pd.DataFrame, names: Iterable[str]) -> str | None:
    columns = {str(column).strip().lower(): column for column in df.columns}
    return next((columns[name.lower()] for name in names if name.lower() in columns), None)

@st.cache_data(show_spinner=False)
def load_data(path: str) -> pd.DataFrame:
    df = pd.read_csv(path)

    for key, names in ALIASES.items():
        column = find_column(df, names)

        if column and column != key:
            df[key] = df[column]
        elif key not in df:
            df[key] = pd.NA

    raw_rating = df["rating"].copy()
    for key in ["rating", "latitude", "longitude", "hygiene", "structural", "management"]:
        df[key] = pd.to_numeric(df[key], errors="coerce")

    df["rating_date"] = pd.to_datetime(df["rating_date"], errors="coerce")
    df["year"] = df["rating_date"].dt.year

    if "RatingYear" in df:
        df["year"] = df["year"].fillna(pd.to_numeric(df["RatingYear"], errors="coerce"))

    df["locality"] = df["locality"].fillna("Unknown locality").astype(str).replace(
        {"": "Unknown locality", "nan": "Unknown locality", "Not provided": "Unknown locality"}
    )

    df["business_type"] = df["business_type"].fillna("Unknown business type").astype(str)
    df["rating_label"] = df["rating"].map(lambda value: str(int(value)) if pd.notna(value) else "")

    if "RatingCategory" in df:
        df.loc[df["RatingCategory"].eq("AwaitingInspection"), "rating_label"] = "Awaiting inspection"
        df.loc[df["RatingCategory"].eq("Exempt"), "rating_label"] = "Exempt"

    raw_labels = raw_rating.astype("string").str.strip().str.lower()
    df.loc[df["rating_label"].eq("") & raw_labels.str.contains("await", na=False), "rating_label"] = "Awaiting inspection"
    df.loc[df["rating_label"].eq("") & raw_labels.str.contains("exempt", na=False), "rating_label"] = "Exempt"

    status = df["RatingStatus"] if "RatingStatus" in df else pd.Series("Unknown", index=df.index)
    df.loc[df["rating_label"].eq(""), "rating_label"] = status.fillna("Unknown")
    return df

def rated(df: pd.DataFrame) -> pd.DataFrame:
    return df[df["rating"].between(0, 5)].copy()

def filtered_data(df: pd.DataFrame, filters: dict) -> pd.DataFrame:
    result = df

    if filters["locality"]:
        result = result[result["locality"].isin(filters["locality"])]
    if filters["business_type"]:
        result = result[result["business_type"].isin(filters["business_type"])]
    if filters["ratings"]:
        result = result[result["rating_label"].isin(filters["ratings"])]
    if filters["years"]:
        result = result[result["year"].isin(filters["years"])]

    return result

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

def rating_chart(df: pd.DataFrame, title: str = "food hygiene rating distribution") -> go.Figure:
    counts = (
        df["rating_label"].value_counts()
        .reindex(RATING_ORDER, fill_value=0)
        .rename_axis("Rating")
        .reset_index(name="Businesses")
    )

    figure = px.bar(
        counts,
        x="Rating",
        y="Businesses",
        color="Rating",
        title=title,
        color_discrete_map=RATING_COLOURS,
        category_orders={"Rating": RATING_ORDER},
    )

    return figure.update_layout(showlegend=False)

def show_warning_for_missing_columns(df: pd.DataFrame) -> None:
    missing = [key for key in ["business_name", "business_type", "locality", "rating"] if df[key].isna().all()]
    if missing:
        st.warning("expected fields were not found: " + ", ".join(missing) + ". Related analyses are limited.")

def sidebar_filters(df: pd.DataFrame) -> tuple[str, dict]:
    pages = ["overview", "inspection trends", "business type analysis", "inspection score analysis", "business explorer"]
    page = st.sidebar.radio("dashboard page", pages)

    options = {
        "locality": sorted(df["locality"].dropna().unique()),
        "business_type": sorted(df["business_type"].dropna().unique()),
        "ratings": [x for x in RATING_ORDER if x in df["rating_label"].unique()],
        "years": sorted(df["year"].dropna().astype(int).unique()),
    }

    filters = {
        "locality": st.sidebar.multiselect("locality", options["locality"], key="filter_locality"),
        "business_type": st.sidebar.multiselect("business type", options["business_type"], key="filter_type"),
        "ratings": st.sidebar.multiselect("food hygiene rating", options["ratings"], key="filter_rating"),
        "years": st.sidebar.multiselect("inspection year", options["years"], key="filter_year"),
    }

    st.sidebar.caption(
        "percentages for rating performance use numerical ratings only. awaiting and exempt records remain separate."
    )
    return page, filters

def overview(df: pd.DataFrame) -> None:
    st.subheader("cardiff food hygiene analysis")
    st.caption("explore registered food businesses, inspection outcomes and data quality.")

    rated_df = rated(df)
    high = rated_df["rating"].isin([4, 5]).sum()
    low = rated_df["rating"].isin([0, 1, 2]).sum()

    cards = [
        ("Registered Businesses", f"{len(df):,}"),
        ("Rated 4 or 5", f"{high:,} ({safe_percent(high, len(rated_df)):.1f}%)"),
        ("Rated 0-2", f"{low:,} ({safe_percent(low, len(rated_df)):.1f}%)"),
        ("Awaiting Inspection", f"{(df['rating_label'] == 'Awaiting inspection').sum():,}"),
        ("Exempt", f"{(df['rating_label'] == 'Exempt').sum():,}"),
    ]

    cols = st.columns(5)
    for i, (label, value) in enumerate(cards):
        cols[i % 5].metric(label, value)

    st.plotly_chart(rating_chart(df), use_container_width=True)
    st.markdown("##### what the data tells us")
    st.info(interpretation(df))

    st.markdown("<div style='margin-top: 20px;'></div>", unsafe_allow_html=True)

    st.markdown("##### rating categories")
    st.markdown(
        "**5** : Very Good, **4** : Good, **3** : Generally Satisfactory, "
        "**2** : Improvement Necessary, **1** : Major Improvement Necessary, "
        "**0** : Urgent Improvement Necessary"
    )
    st.markdown("**Awaiting-Inspection** and **Exempt** businesses are not numerical ratings.")

def trends(df: pd.DataFrame) -> None:
    st.subheader("inspection trends")

    trend = rated(df).dropna(subset=["year"]).groupby("year").agg(
        rated_businesses=("rating", "size"),
        average_rating=("rating", "mean"),
        good=("rating", lambda s: s.isin([4, 5]).sum()),
        poor=("rating", lambda s: s.isin([0, 1, 2]).sum()),
    ).reset_index()

    if trend.empty:
        st.warning("no dated numerical ratings are available.")
        return

    trend["good_pct"] = trend.apply(lambda r: safe_percent(r["good"], r["rated_businesses"]), axis=1)
    trend["poor_pct"] = trend.apply(lambda r: safe_percent(r["poor"], r["rated_businesses"]), axis=1)

    metric = st.selectbox("trend measure", ["average rating", "good ratings (%)", "poor ratings (%)", "rated businesses"])
    column = {
        "average rating": "average_rating",
        "good ratings (%)": "good_pct",
        "poor ratings (%)": "poor_pct",
        "rated businesses": "rated_businesses",
    }[metric]
    fig = px.line(
        trend,
        x="year",
        y=column,
        markers=True,
        hover_data=["rated_businesses"],
        labels={column: metric, "year": "inspection year"},
        title=f"{metric} by inspection year",
    )
    st.plotly_chart(fig, use_container_width=True)

    latest = int(trend["year"].max())
    latest_date = df["rating_date"].max()

    if latest_date is not pd.NaT and latest_date and latest_date.month < 12:
        st.warning(
            f"{latest} is an incomplete year (latest date in the data: {latest_date.date()}). "
            "compare it cautiously with full years."
        )

    st.dataframe(
        trend.style.format({"average_rating": "{:.2f}", "good_pct": "{:.1f}%", "poor_pct": "{:.1f}%"}),
        use_container_width=True,
        hide_index=True,
    )
    monthly = rated(df).dropna(subset=["rating_date"]).assign(
        month=lambda x: x["rating_date"].dt.to_period("M").astype(str)
    )

    if not monthly.empty:
        monthly = monthly.groupby("month").size().reset_index(name="rated_businesses")
        st.markdown("###### monthly inspection activity")
        st.plotly_chart(
            px.line(
                monthly,
                x="month",
                y="rated_businesses",
                markers=True,
                labels={"month": "Month", "rated_businesses": "Rated businesses"},
            ),
            use_container_width=True,
        )

    st.markdown("##### what the data tells us")
    st.info("Yearly patterns describe the businesses observed in each year. changes in averages may also reflect sample size, business composition and an incomplete latest year; they do not by themselves prove hygiene is improving or worsening.")

def business_types(df: pd.DataFrame) -> None:
    st.subheader("business type analysis")
    minimum = st.slider("minimum rated businesses for type comparisons", 1, 200, 30)

    rated_df = rated(df)
    grouped = rated_df.groupby("business_type").agg(
        businesses=("rating", "size"),
        average_rating=("rating", "mean"),
        poor=("rating", lambda s: s.isin([0, 1, 2]).sum()),
        good=("rating", lambda s: s.isin([4, 5]).sum()),
    ).reset_index()

    grouped["poor_pct"] = grouped.apply(lambda r: safe_percent(r["poor"], r["businesses"]), axis=1)
    grouped["good_pct"] = grouped.apply(lambda r: safe_percent(r["good"], r["businesses"]), axis=1)
    comparable = grouped[grouped["businesses"] >= minimum].sort_values("poor_pct", ascending=False)

    st.plotly_chart(
        px.bar(
            comparable,
            x="business_type",
            y="poor_pct",
            hover_data=["businesses"],
            labels={"poor_pct": "Ratings 0–2 (%)", "business_type": "business type"},
            title="poor-rating share by business type",
        ),
        use_container_width=True,
    )

    st.dataframe(
        grouped.sort_values("businesses", ascending=False).style.format(
            {"average_rating": "{:.2f}", "poor_pct": "{:.1f}%", "good_pct": "{:.1f}%"}
        ),
        use_container_width=True,
        hide_index=True,
    )

    st.markdown("##### what the data tells us")
    if comparable.empty:
        st.info("No business type meets the selected minimum sample size.")
    else:
        top = comparable.iloc[0]
        st.info(
            f"{top['business_type']} has the highest observed 0–2 share among types with at least {minimum} "
            f"rated businesses ({top['poor_pct']:.1f}%). This is an association, not evidence that business "
            "type causes poor hygiene."
        )

def score_analysis(df: pd.DataFrame) -> None:
    st.subheader("inspection score analysis")

    score_columns = {
        "hygiene": "hygiene",
        "structural condition": "structural",
        "confidence in management": "management",
    }
    
    available = [column for column in score_columns.values() if df[column].notna().any()]
    if not available:
        st.warning("no inspection score columns with numeric values are available.")
        return

    score_df = df[["rating", *available]].dropna()
    summary = score_df[available].agg(["mean", "count"]).T.rename(columns={"mean": "Average score", "count": "Records"})
    st.dataframe(summary.style.format({"Average score": "{:.2f}"}), use_container_width=True)
    
    correlation = score_df[["rating", *available]].corr()
    st.plotly_chart(
        px.imshow(correlation, text_auto=".2f", color_continuous_scale="RdBu_r", title="correlation matrix"),
        use_container_width=True,
    )
    st.markdown("##### what the data tells us")
    st.info("Inspection score dimensions use a problems-oriented scale in the source data, while higher overall ratings indicate better performance. negative correlations can therefore be expected. correlation describes association and does not establish causation.")

def explorer(df: pd.DataFrame) -> None:
    st.subheader("business explorer")

    search = st.text_input("search business name")
    result = df.copy()
    if search:
        result = result[result["business_name"].astype(str).str.contains(search, case=False, na=False)]
    years = sorted(result["year"].dropna().astype(int).unique())

    if years:
        selected_years = st.multiselect("inspection year", years)
        if selected_years:
            result = result[result["year"].isin(selected_years)]

    columns = ["business_name", "business_type", "locality", "address", "postcode", "rating_label", "rating_date", "hygiene", "structural", "management", "latitude", "longitude"]

    display = result[[c for c in columns if c in result]].rename(
        columns={
            "business_name": "Business name",
            "business_type": "business type",
            "locality": "locality",
            "address": "Address",
            "postcode": "Postcode",
            "rating_label": "Rating",
            "rating_date": "Rating date",
            "hygiene": "Hygiene score",
            "structural": "Structural score",
            "management": "Management score",
            "latitude": "Latitude",
            "longitude": "Longitude",
        }
    )

    st.write(f"{len(display):,} businesses")
    st.dataframe(display, use_container_width=True, hide_index=True)

def run_dashboard() -> None:
    if not DATA_PATH.exists():
        st.error(f"Processed dataset not found at {DATA_PATH}.")
        st.stop()

    df = load_data(str(DATA_PATH))
    show_warning_for_missing_columns(df)

    page, filters = sidebar_filters(df)
    current = filtered_data(df, filters)
    st.sidebar.caption(f"Showing {len(current):,} of {len(df):,} records")

    if page == "overview":
        overview(current)
    elif page == "inspection trends":
        trends(current)
    elif page == "business type analysis":
        business_types(current)
    elif page == "inspection score analysis":
        score_analysis(current)
    else:
        explorer(current)

run_dashboard()