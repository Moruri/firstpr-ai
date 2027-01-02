"""FirstPR workshop form. Launch with python -m streamlit run app.py."""

import argparse
import json

import streamlit as st

from firstpr import SAMPLE, fetch_issues, match_reason, parse_repo, ranked_matches, text_matches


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
        st.caption(
            "Separate entries with commas. Add interests to search titles and "
            "descriptions, or leave them blank to match skill labels."
        )
        submitted = st.form_submit_button("Find issues", type="primary")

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
            issues = fetch_issues(source)
        except argparse.ArgumentTypeError:
            st.error("Use owner/name, such as Moruri/firstpr-ai, or leave Repository blank.")
            return
        except (OSError, ValueError):
            st.error("Could not read issues from GitHub.")
            return
    else:
        issues = json.loads(SAMPLE.read_text(encoding="utf-8"))
        source = f"Offline sample ({len(issues)} fictional issues)"

    if interests:
        matches = text_matches(issues, skills, interests)
        reason = "Shared words"
    else:
        matches = ranked_matches(issues, skills)
        reason = "Matching labels"

    st.subheader(f"Top matches ({len(matches)})")
    st.caption(source)
    for match in matches:
        issue = match.issue
        with st.container(border=True):
            st.text(f"#{issue['number']} {issue['title']}")
            st.text(f"{reason} {match_reason(match)}")
            url = issue.get("url")
            if url and url.startswith("https://github.com/"):
                st.link_button(f"View #{issue['number']} on GitHub", url)


if __name__ == "__main__":
    main()
