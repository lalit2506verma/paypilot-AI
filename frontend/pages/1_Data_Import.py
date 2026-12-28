import requests
import streamlit as st


API_URL = "http://127.0.0.1:8000/api/imports/excel"

st.set_page_config(
    page_title="Data Import",
    layout="wide"
)

st.title("Business Data Import")

st.caption(
    "Upload your customer, invoice and payment records."
)

st.divider()

uploaded_file = st.file_uploader(
    "Upload Excel workbook",
    type=["xlsx"]
)

if uploaded_file is not None:

    st.write(
        f"Selected file: {uploaded_file.name}"
    )

    if st.button(
        "Validate and Import",
        type="primary"
    ):

        with st.spinner("Processing workbook..."):

            try:

                response = requests.post(
                    API_URL,
                    files={
                        "file": (
                            uploaded_file.name,
                            uploaded_file.getvalue(),
                            "application/vnd.openxmlformats-"
                            "officedocument.spreadsheetml.sheet"
                        )
                    },
                    timeout=60
                )

                result = response.json()

                if response.status_code == 201:

                    st.success(result["message"])

                    summary = result["summary"]

                    col1, col2, col3, col4 = st.columns(4)

                    col1.metric(
                        "Customers",
                        summary["customers"]
                    )

                    col2.metric(
                        "Invoices",
                        summary["invoices"]
                    )

                    col3.metric(
                        "Payments",
                        summary["payments"]
                    )

                    col4.metric(
                        "Allocations",
                        summary["allocations"]
                    )

                    st.caption(
                        f"Data as of: {result['source_as_of']}"
                    )

                    if result["warnings"]:

                        st.subheader("Import Warnings")

                        for warning in result["warnings"]:

                            st.warning(warning)

                else:

                    detail = result.get(
                        "detail",
                        "Import failed"
                    )

                    if isinstance(detail, dict):

                        st.error(
                            detail.get(
                                "message",
                                "Validation failed"
                            )
                        )

                        for error in detail.get("errors", []):

                            st.error(error)

                    else:

                        st.error(detail)

            except requests.RequestException:

                st.error(
                    "Unable to connect to PayPilot backend"
                )

            except ValueError:

                st.error(
                    "Server returned an invalid response"
                )