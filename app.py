import streamlit as st
from stream_lit.pages import run_dashboard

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

run_dashboard()