"""Streamlit app for generating possible work email addresses from contact sheets."""

from __future__ import annotations

import pandas as pd
import streamlit as st

from email_utils import (
    CORE_PATTERNS,
    EMAIL_PATTERNS,
    INITIALS_PATTERNS,
    REVERSE_PATTERNS,
    build_output_dataframe,
    find_matching_column,
    generate_emails,
    normalize_columns,
)


st.set_page_config(
    page_title="Email Permutation Generator",
    page_icon="✉️",
    layout="wide",
)

st.title("✉️ Possible Email Generator")
st.markdown(
    "Upload a **CSV** or **Excel** file containing `First Name`, `Last Name`, "
    "`Company Name`, and/or `Website` (domain) columns to generate all common "
    "work email permutations and download the result as a CSV."
)


@st.cache_data(show_spinner=False)
def load_uploaded_file(file_bytes: bytes, filename: str) -> pd.DataFrame:
    """Load an uploaded CSV or Excel file into a DataFrame with trimmed headers."""
    from io import BytesIO

    buffer = BytesIO(file_bytes)
    lower_name = filename.lower()
    if lower_name.endswith(".csv"):
        df = pd.read_csv(buffer)
    else:
        df = pd.read_excel(buffer)
    return normalize_columns(df)


with st.sidebar:
    st.header("Output Settings")
    output_mode = st.radio(
        "Row layout",
        options=[
            "One row per person (all emails in possible_mail)",
            "One row per generated email (expanded)",
        ],
        index=0,
    )
    explode_rows = output_mode.startswith("One row per generated email")

    separator_label = st.selectbox(
        "Email separator (grouped mode)",
        options=["Comma (, )", "Semicolon (; )", "Newline (\\n)"],
        index=0,
        disabled=explode_rows,
    )
    separator_map = {
        "Comma (, )": ", ",
        "Semicolon (; )": "; ",
        "Newline (\\n)": "\n",
    }
    separator = separator_map[separator_label]

    lowercase = st.checkbox("Lowercase generated emails", value=True)
    include_extra = st.checkbox(
        "Include Company Name and Domain columns",
        value=False,
    )

    st.divider()
    st.header("Email Patterns")
    pattern_choice = st.radio(
        "Select pattern set",
        options=[
            "All (30)",
            "Core Patterns (13)",
            "Reverse Patterns (13)",
            "Initials Patterns (4)",
        ],
        index=0,
    )

pattern_map = {
    "All (30)": EMAIL_PATTERNS,
    "Core Patterns (13)": CORE_PATTERNS,
    "Reverse Patterns (13)": REVERSE_PATTERNS,
    "Initials Patterns (4)": INITIALS_PATTERNS,
}
active_patterns = pattern_map[pattern_choice]

with st.expander(f"Active Email Patterns ({len(active_patterns)})", expanded=False):
    sample_emails = generate_emails(
        "Sally",
        "Smith",
        "company.com",
        lowercase=lowercase,
        patterns=active_patterns,
    )
    st.code("\n".join(sample_emails), language="text")


uploaded_file = st.file_uploader(
    "Upload contact sheet (.csv, .xlsx, .xlsm, .xls)",
    type=["csv", "xlsx", "xlsm", "xls"],
)

if uploaded_file is None:
    st.info(
        "Upload a file above to get started. Expected columns: "
        "`First Name`, `Last Name`, `Company Name`, and optionally `Website`."
    )
    st.stop()

try:
    raw_df = load_uploaded_file(uploaded_file.getvalue(), uploaded_file.name)
except Exception as exc:
    st.error(f"Could not read `{uploaded_file.name}`: {exc}")
    st.stop()

if raw_df.empty:
    st.warning("The uploaded file has no rows.")
    st.stop()

columns = raw_df.columns.tolist()
none_option = "(None)"

default_first = find_matching_column(columns, ("first name", "firstname", "first"))
default_last = find_matching_column(columns, ("last name", "lastname", "last"))
default_company = find_matching_column(columns, ("company name", "company", "organization"))
default_website = find_matching_column(columns, ("website", "domain", "url", "company website"))

with st.expander("Column Mapping", expanded=not (default_first and default_last)):
    col1, col2, col3, col4 = st.columns(4)
    with col1:
        first_col = st.selectbox(
            "First Name",
            options=columns,
            index=columns.index(default_first) if default_first in columns else 0,
        )
    with col2:
        last_col = st.selectbox(
            "Last Name",
            options=columns,
            index=columns.index(default_last) if default_last in columns else min(1, len(columns) - 1),
        )
    with col3:
        company_options = [none_option] + columns
        company_choice = st.selectbox(
            "Company Name",
            options=company_options,
            index=company_options.index(default_company) if default_company in company_options else 0,
        )
        company_col = None if company_choice == none_option else company_choice
    with col4:
        website_options = [none_option] + columns
        website_choice = st.selectbox(
            "Website / Domain",
            options=website_options,
            index=website_options.index(default_website) if default_website in website_options else 0,
        )
        website_col = None if website_choice == none_option else website_choice

if not company_col and not website_col:
    st.error("Please map at least one of `Website / Domain` or `Company Name` to derive email domains.")
    st.stop()

result_df = build_output_dataframe(
    raw_df,
    first_col=first_col,
    last_col=last_col,
    company_col=company_col,
    website_col=website_col,
    lowercase=lowercase,
    explode_rows=explode_rows,
    separator=separator,
    include_company_and_domain=include_extra,
    patterns=active_patterns,
)

metric_col1, metric_col2 = st.columns(2)
metric_col1.metric("Input Contacts", len(raw_df))
if explode_rows:
    metric_col2.metric("Generated Emails", len(result_df))
else:
    total_generated = sum(
        len(val.split(separator)) for val in result_df["possible_mail"] if isinstance(val, str) and val
    )
    metric_col2.metric("Generated Emails", total_generated)

st.subheader("Generated Emails Preview")
st.dataframe(result_df, use_container_width=True)

csv_bytes = result_df.to_csv(index=False).encode("utf-8")
base_name = uploaded_file.name.rsplit(".", 1)[0]
st.download_button(
    label="Download Possible Emails CSV",
    data=csv_bytes,
    file_name=f"{base_name}_possible_emails.csv",
    mime="text/csv",
    type="primary",
)
