import requests
import streamlit as st

st.set_page_config(
    page_title="PayPilot AI",
    page_icon=":robot_face:",
    layout="wide"
)

st.title("PayPilot AI")

st.caption("Intelligent Accounts Receivable Agent")

st.divider()

try:
    response = requests.get(
        "http://127.0.0.1:8000/health",
        timeout=5
    )

    response.raise_for_status()

    st.success("Backend connected successfully")

except requests.RequestExeception:
    st.error("Unable to connect to the backend")


try:
    response = requests.get(
        "http://127.0.0.1:8000/health/database",
        timeout=5
    )

    response.raise_for_status()

    st.success("Database connected successfully")

except requests.RequestException:
    st.error("Unable to connect to the database")
