"""streamlit page renderers for the Cardiff food hygiene dashboard."""

import pandas as pd
import plotly.express as px
import streamlit as st

from .analysis import interpretation, safe_percent
from .charts import RATING_COLOURS, rating_chart
from .data import DATA_PATH, RATING_ORDER, filtered_data, load_data, rated

def show_warning_for_missing_columns(df: pd.DataFrame) -> None:
    missing = [key for key in ["business_name", "business_type", "locality", "rating"] if df[key].isna().all()]
    if missing:
        st.warning("expected fields were not found: " + ", ".join(missing) + ". Related analyses are limited.")

def sidebar_filters(df: pd.DataFrame) -> tuple[str, dict]:
    st.sidebar.header("Filters")
    
    pages = ["Overview", "Geographic Analysis", "Inspection Trends", "Business Type Analysis",
             "Inspection Score Analysis", "Sensitivity Analysis", "Business Explorer"]
    page = st.sidebar.radio("Dashboard page", pages)

    if st.sidebar.button("Reset filters"):
        for key in ["filter_locality", "filter_type", "filter_rating", "filter_year"]:
            st.session_state.pop(key, None)
        st.rerun()

    options = {
        "locality": sorted(df["locality"].dropna().unique()),
        "business_type": sorted(df["business_type"].dropna().unique()),
        "ratings": [x for x in RATING_ORDER if x in df["rating_label"].unique()],
        "years": sorted(df["year"].dropna().astype(int).unique()),
    }
    
    filters = {
        "locality": st.sidebar.multiselect("Locality", options["locality"], key="filter_locality"),
        "business_type": st.sidebar.multiselect("Business type", options["business_type"], key="filter_type"),
        "ratings": st.sidebar.multiselect("Food hygiene rating", options["ratings"], key="filter_rating"),
        "years": st.sidebar.multiselect("Inspection year", options["years"], key="filter_year"),
    }

    st.sidebar.caption("percentages for rating performance use numerical ratings only. awaiting and exempt records remain separate.")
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
        # ("Average Numerical Rating", f"{rated_df['rating'].mean():.2f}" if not rated_df.empty else "N/A"),
        # ("Valid Coordinates", f"{df['valid_coordinates'].sum():,} ({safe_percent(df['valid_coordinates'].sum(), len(df)):.1f}%)"),
    ]

    cols = st.columns(5)
    for i, (label, value) in enumerate(cards):
        cols[i % 5].metric(label, value)

    st.plotly_chart(rating_chart(df), use_container_width=True)
    st.markdown("##### what the data tells us")
    st.info(interpretation(df))

    st.markdown("<div style='margin-top: 20px;'></div>", unsafe_allow_html=True)
    
    st.markdown("##### rating categories")
    st.markdown("**5** : Very Good, **4** : Good, **3** : Generally Satisfactory, **2** : Improvement Necessary, **1** : Major Improvement Necessary, **0** : Urgent Improvement Necessary")
    st.markdown("**Awaiting-Inspection** and **Exempt** businesses are not numerical ratings.")

def geographic(df: pd.DataFrame) -> None:
    st.subheader("geographic analysis")
    map_df = df[df["valid_coordinates"]].copy()

    if map_df.empty:
        st.warning("no valid coordinates are available for the current selection.")
    else:
        fig = px.scatter_map(map_df, lat="latitude", lon="longitude", color="rating_label",
                             hover_name="business_name", hover_data=["locality", "business_type"],
                             category_orders={"rating_label": RATING_ORDER},
                             color_discrete_map=RATING_COLOURS, map_style="open-street-map",
                             zoom=10, height=550, title="businesses with valid coordinates")
        fig.update_layout(margin={"r": 0, "t": 40, "l": 0, "b": 0})
        st.plotly_chart(fig, use_container_width=True)

    # rated_df = rated(df)
    # grouped = rated_df.groupby("locality").agg(
    #     businesses=("rating", "size"),
    #     low_rated=("rating", lambda s: s.isin([0, 1, 2]).sum()),
    # ).reset_index()

    # grouped["low_rate"] = grouped.apply(lambda r: safe_percent(r["low_rated"], r["businesses"]), axis=1)
    # minimum = st.slider("minimum rated businesses for locality comparisons", 1, 100, 20)
    # comparable = grouped[grouped["businesses"] >= minimum].sort_values("low_rate", ascending=False)

    # if comparable.empty:
    #     st.info("no locality meets the selected minimum sample size.")
    # else:
    #     fig = px.bar(comparable.head(20), x="low_rate", y="locality", orientation="h",
    #                  labels={"low_rate": "Low-rated businesses (%)", "locality": "Locality"},
    #                  hover_data=["businesses", "low_rated"], title="low-rating share by locality")
    #     st.plotly_chart(fig, use_container_width=True)

    # st.markdown("##### what the data tells us")
    # st.info(interpretation(df, minimum))
    # st.caption("localities with fewer than the selected minimum are excluded from ranking to avoid over-interpreting small samples. unknown locality is retained as a visible category.")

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
    column = {"average rating": "average_rating", "good ratings (%)": "good_pct", "poor ratings (%)": "poor_pct", "rated businesses": "rated_businesses"}[metric]
    fig = px.line(trend, x="year", y=column, markers=True, hover_data=["rated_businesses"],
                  labels={column: metric, "year": "Inspection year"}, title=f"{metric} by inspection year")
    st.plotly_chart(fig, use_container_width=True)

    latest = int(trend["year"].max())
    latest_date = df["rating_date"].max()

    if latest_date is not pd.NaT and latest_date and latest_date.month < 12:
        st.warning(f"{latest} is an incomplete year (latest date in the data: {latest_date.date()}). compare it cautiously with full years.")
    
    st.dataframe(trend.style.format({"average_rating": "{:.2f}", "good_pct": "{:.1f}%", "poor_pct": "{:.1f}%"}), use_container_width=True, hide_index=True)
    monthly = rated(df).dropna(subset=["rating_date"]).assign(month=lambda x: x["rating_date"].dt.to_period("M").astype(str))
    
    if not monthly.empty:
        monthly = monthly.groupby("month").size().reset_index(name="rated_businesses")
        st.markdown("###### monthly inspection activity")
        st.plotly_chart(px.line(monthly, x="month", y="rated_businesses", markers=True,
                                labels={"month": "Month", "rated_businesses": "Rated businesses"}),
                        use_container_width=True)
        
    st.markdown("##### what the data tells us")
    st.info("yearly patterns describe the businesses observed in each year. changes in averages may also reflect sample size, business composition and an incomplete latest year; they do not by themselves prove hygiene is improving or worsening.")

def business_types(df: pd.DataFrame) -> None:
    st.title("Business Type Analysis")
    minimum = st.slider("Minimum rated businesses for type comparisons", 1, 200, 30)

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

    st.plotly_chart(px.bar(comparable, x="business_type", y="poor_pct", hover_data=["businesses"],
                           labels={"poor_pct": "Ratings 0–2 (%)", "business_type": "Business type"},
                           title="Poor-rating share by business type"), use_container_width=True)
    
    st.dataframe(grouped.sort_values("businesses", ascending=False).style.format(
        {"average_rating": "{:.2f}", "poor_pct": "{:.1f}%", "good_pct": "{:.1f}%"}),
        use_container_width=True, hide_index=True)
    
    st.subheader("What the data tells us")

    if comparable.empty:
        st.info("No business type meets the selected minimum sample size.")
    else:
        top = comparable.iloc[0]
        st.info(f"{top['business_type']} has the highest observed 0–2 share among types with at least {minimum} rated businesses ({top['poor_pct']:.1f}%). This is an association, not evidence that business type causes poor hygiene.")

def score_analysis(df: pd.DataFrame) -> None:
    st.subheader("inspection score analysis")

    score_columns = {"hygiene": "hygiene", "structural condition": "structural", "confidence in management": "management"}
    available = [column for column in score_columns.values() if df[column].notna().any()]
    if not available:
        st.warning("no inspection score columns with numeric values are available.")
        return
    
    score_df = df[["rating", *available]].dropna()
    summary = score_df[available].agg(["mean", "count"]).T.rename(columns={"mean": "Average score", "count": "Records"})
    st.dataframe(summary.style.format({"Average score": "{:.2f}"}), use_container_width=True)
    correlation = score_df[["rating", *available]].corr()
    st.plotly_chart(px.imshow(correlation, text_auto=".2f", color_continuous_scale="RdBu_r",
                              title="correlation matrix"), use_container_width=True)
    selected = st.selectbox("score dimension", list(score_columns))
    st.plotly_chart(px.scatter(score_df, x=score_columns[selected], y="rating", opacity=0.45,
                               labels={"rating": "Overall numerical rating", score_columns[selected]: selected},
                               title=f"{selected} and overall rating"), use_container_width=True)
    st.markdown("##### what the data tells us")
    st.info("inspection score dimensions use a problems-oriented scale in the source data, while higher overall ratings indicate better performance. negative correlations can therefore be expected. correlation describes association and does not establish causation.")

def sensitivity(df: pd.DataFrame) -> None:
    st.title("Sensitivity Analysis")
    st.write("The comparisons below keep non-numerical records separate and show how definitions change the headline result.")

    rated_df = rated(df)
    n = len(rated_df)

    rows = [
        ("Good = 4 or 5", int(rated_df["rating"].isin([4, 5]).sum()), safe_percent(rated_df["rating"].isin([4, 5]).sum(), n)),
        ("Good = 5 only", int(rated_df["rating"].eq(5).sum()), safe_percent(rated_df["rating"].eq(5).sum(), n)),
        ("Poor = 0, 1 or 2", int(rated_df["rating"].isin([0, 1, 2]).sum()), safe_percent(rated_df["rating"].isin([0, 1, 2]).sum(), n)),
        ("Poor = 0, 1, 2 or 3", int(rated_df["rating"].isin([0, 1, 2, 3]).sum()), safe_percent(rated_df["rating"].isin([0, 1, 2, 3]).sum(), n)),
    ]

    table = pd.DataFrame(rows, columns=["Definition", "Businesses", "Percentage of numerical ratings"])

    st.dataframe(table.style.format({"Percentage of numerical ratings": "{:.1f}%"}), use_container_width=True, hide_index=True)
    st.bar_chart(table.set_index("Definition")["Percentage of numerical ratings"])
    st.metric("Awaiting inspection excluded", int((df["rating_label"] == "Awaiting inspection").sum()))
    st.metric("Exempt excluded", int((df["rating_label"] == "Exempt").sum()))
    st.metric("Valid geographical coordinates", f"{df['valid_coordinates'].sum():,} / {len(df):,} ({safe_percent(df['valid_coordinates'].sum(), len(df)):.1f}%)")

    years = sorted(rated_df["year"].dropna().astype(int).unique())
    if years:
        selected = st.slider("Compare through year", min(years), max(years), max(years))
        period = rated_df[rated_df["year"] <= selected]
        st.write(f"Through {selected}: {safe_percent(period['rating'].isin([4, 5]).sum(), len(period)):.1f}% good and {safe_percent(period['rating'].isin([0, 1, 2]).sum(), len(period)):.1f}% poor ({len(period):,} numerical ratings).")
    
    st.subheader("What the data tells us")
    st.info("If conclusions change materially when thresholds or periods change, report the sensitivity rather than presenting one definition as definitive. Records without coordinates are excluded from maps only, not from overall rating calculations.")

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
    
    display = result[[c for c in columns if c in result]].rename(columns={
        "business_name": "Business name", "business_type": "Business type", "locality": "Locality", "address": "Address", "postcode": "Postcode", "rating_label": "Rating",
        "rating_date": "Rating date", "hygiene": "Hygiene score", "structural": "Structural score", "management": "Management score", "latitude": "Latitude", "longitude": "Longitude",
    })

    st.write(f"{len(display):,} businesses")
    st.dataframe(display, use_container_width=True, hide_index=True)
    st.download_button("Download filtered results (CSV)", display.to_csv(index=False).encode("utf-8"), "cardiff_food_hygiene_filtered.csv", "text/csv")

def run_dashboard() -> None:
    if not DATA_PATH.exists():
        st.error(f"Processed dataset not found at {DATA_PATH}.")
        st.stop()
        
    df = load_data(str(DATA_PATH))
    show_warning_for_missing_columns(df)

    page, filters = sidebar_filters(df)
    current = filtered_data(df, filters)
    st.sidebar.caption(f"Showing {len(current):,} of {len(df):,} records")
    
    if page == "Overview":
        overview(current)
    elif page == "Geographic Analysis":
        geographic(current)
    elif page == "Inspection Trends":
        trends(current)
    elif page == "Business Type Analysis":
        business_types(current)
    elif page == "Inspection Score Analysis":
        score_analysis(current)
    elif page == "Sensitivity Analysis":
        sensitivity(current)
    else:
        explorer(current)