"""FirstPR workshop form. Launch with python -m streamlit run app.py."""

import argparse
import json

import streamlit as st

from firstpr import SAMPLE, parse_repo


def entries(value):
    """Keep multiword terms together and ignore empty comma-separated items."""
    return [item.strip() for item in value.split(",") if item.strip()]


def main():
    st.set_page_config(page_title="FirstPR", page_icon="🌱")
    st.title("FirstPR")
    st.write("What would you like to work on?")
    with st.form("contributor"):
        repository = st.text_input("Repository", placeholder="owner/name")
        st.caption("Leave this blank to use the offline sample.")
        skills = st.text_input("Skills", value="python, pytest")
        interests = st.text_input("Interests (optional)", placeholder="CSV files, testing")
        st.caption("Separate skills and interests with commas.")
        submitted = st.form_submit_button("Preview search", type="primary")

    if not submitted:
        return

    skills = entries(skills)
    interests = entries(interests)
    if not skills:
        st.error("Enter at least one skill, such as python or pytest.")
        return

    repository = repository.strip()
    if repository:
        try:
            source = parse_repo(repository)
        except argparse.ArgumentTypeError:
            st.error("Use owner/name, such as Moruri/firstpr-ai, or leave Repository blank.")
            return
    else:
        issues = json.loads(SAMPLE.read_text(encoding="utf-8"))
        source = f"Offline sample ({len(issues)} fictional issues)"

    st.subheader("Search preview")
    st.text(f"Repository: {source}")
    st.text(f"Skills: {', '.join(skills)}")
    st.text(f"Interests: {', '.join(interests) or 'Any'}")


if __name__ == "__main__":
    main()
