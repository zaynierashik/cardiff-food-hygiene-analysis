"""data loading, validation and filtering helpers."""

from pathlib import Path
from typing import Iterable

import pandas as pd
import streamlit as st

DATA_PATH = Path(__file__).parent.parent / "data" / "processed" / "preprocessed_data.csv"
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
    df["valid_coordinates"] = df["latitude"].between(-90, 90) & df["longitude"].between(-180, 180)
    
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