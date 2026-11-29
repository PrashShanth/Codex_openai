"""Streamlit dashboard for the RepoInsight FastAPI service."""

import os
from datetime import datetime
from pathlib import Path
from typing import Any

import httpx
import pandas as pd
import streamlit as st
from dotenv import load_dotenv

load_dotenv(Path(__file__).with_name(".env"))

API_BASE_URL = os.getenv("REPOINSIGHT_API_URL", "http://127.0.0.1:8000").rstrip("/")


def _format_date(value: str | None) -> str:
    """Format API timestamps consistently for the dashboard."""

    if not value:
        return "—"
    try:
        return datetime.fromisoformat(value.replace("Z", "+00:00")).strftime("%b %d, %Y")
    except ValueError:
        return value

st.set_page_config(
    page_title="RepoInsight · GitHub Analyzer",
    page_icon="🔎",
    layout="wide",
    initial_sidebar_state="collapsed",
)

st.markdown(
    """
    <style>
      @import url('https://fonts.googleapis.com/css2?family=DM+Sans:wght@400;500;600;700&family=Manrope:wght@500;600;700;800&display=swap');
      :root { --ink: #17243a; --muted: #6b7890; --blue: #4669ee; --line: #e6eaf0; }
      html, body, [class*="css"] { font-family: 'DM Sans', sans-serif; }
      .stApp { background: #f5f7fb; }
      .block-container { max-width: 1180px; padding-top: 2rem; padding-bottom: 3rem; }
      h1, h2, h3 { font-family: 'Manrope', sans-serif !important; color: var(--ink); letter-spacing: -.035em; }
      h1 { font-size: 2.45rem !important; font-weight: 800 !important; }
      .eyebrow { margin-bottom: .4rem; color: var(--blue); font-size: .72rem; font-weight: 800; letter-spacing: .13em; text-transform: uppercase; }
      .hero-copy { max-width: 670px; color: var(--muted); font-size: 1rem; line-height: 1.65; }
      div[data-testid="stForm"] { padding: 1.2rem 1.3rem; border: 1px solid var(--line); border-radius: 16px; background: #fff; box-shadow: 0 8px 24px rgba(22,39,72,.04); }
      div[data-testid="stMetric"] { padding: 1rem 1.1rem; border: 1px solid var(--line); border-radius: 14px; background: #fff; }
      div[data-testid="stMetricLabel"] { color: var(--muted); }
      div[data-testid="stMetricValue"] { color: var(--ink); font-family: 'Manrope', sans-serif; }
      .section-label { margin: .35rem 0 .85rem; color: var(--muted); font-size: .75rem; font-weight: 700; letter-spacing: .1em; text-transform: uppercase; }
      .repo-card { padding: 1.2rem 1.35rem; border: 1px solid var(--line); border-radius: 15px; background: white; }
      .commit-sha { color: var(--blue); font-family: ui-monospace, monospace; font-size: .78rem; font-weight: 700; }
      .stButton button[kind="primary"] { border-radius: 9px; background: var(--blue); border-color: var(--blue); }
      .stLinkButton a { border-radius: 9px; }
      footer { visibility: hidden; }
    </style>
    """,
    unsafe_allow_html=True,
)

st.markdown('<p class="eyebrow">Repository intelligence</p>', unsafe_allow_html=True)
st.title("RepoInsight")
st.markdown(
    '<p class="hero-copy">Understand a repository at a glance. Enter a public GitHub URL to inspect its activity, language mix, architecture, and code quality.</p>',
    unsafe_allow_html=True,
)

with st.form("repository-form", clear_on_submit=False):
    url_col, button_col = st.columns([5, 1], vertical_alignment="bottom")
    with url_col:
        repository_url = st.text_input(
            "Public GitHub repository URL",
            placeholder="https://github.com/owner/repository",
            help="Public repositories only. Private repository URLs are not accepted.",
        )
    with button_col:
        submitted = st.form_submit_button("Analyze repository", type="primary", use_container_width=True)

if "analysis" not in st.session_state:
    st.session_state.analysis = None

if submitted:
    if not repository_url.strip():
        st.error("Enter a public GitHub repository URL to get started.")
    else:
        try:
            with st.spinner("Reading repository metadata and preparing the AI review…"):
                with httpx.Client(timeout=httpx.Timeout(90.0, connect=10.0)) as client:
                    response = client.post(
                        f"{API_BASE_URL}/api/analyze",
                        json={"repository_url": repository_url.strip()},
                    )
                if response.is_error:
                    try:
                        message = response.json().get("detail", "The analysis request failed.")
                    except (ValueError, AttributeError):
                        message = "The analysis service returned an unexpected response."
                    st.session_state.analysis = None
                    st.error(f"{message} (HTTP {response.status_code})")
                else:
                    st.session_state.analysis = response.json()
        except httpx.TimeoutException:
            st.session_state.analysis = None
            st.error("The analysis timed out. Try again, or use a repository with fewer large files.")
        except httpx.RequestError:
            st.session_state.analysis = None
            st.error("Could not reach the RepoInsight API. Start the FastAPI server and try again.")

analysis: dict[str, Any] | None = st.session_state.analysis
if analysis:
    repo = analysis["repository"]
    summary = analysis["ai_summary"]
    st.write("")

    heading_col, link_col = st.columns([5, 1], vertical_alignment="center")
    with heading_col:
        st.subheader(repo["full_name"])
        st.caption(repo.get("description") or "No repository description provided.")
    with link_col:
        st.link_button("View on GitHub ↗", repo["url"], use_container_width=True)

    languages: dict[str, int] = analysis.get("languages", {})
    language_total = sum(languages.values())
    primary_language = max(languages, key=languages.get) if languages else "Not detected"
    metric_cols = st.columns(5)
    metric_cols[0].metric("Stars", f"{repo['stars']:,}")
    metric_cols[1].metric("Forks", f"{repo['forks']:,}")
    metric_cols[2].metric("Open issues", f"{repo['open_issues']:,}")
    metric_cols[3].metric("Primary language", primary_language)
    metric_cols[4].metric("Languages", len(languages))

    st.write("")
    left, right = st.columns([1.1, 1], gap="large")
    with left:
        st.markdown('<p class="section-label">AI repository review</p>', unsafe_allow_html=True)
        st.subheader(summary["overview"])
        with st.container(border=True):
            st.markdown("**Architecture**")
            st.write(summary["architecture"])
            st.markdown("**Code quality**")
            st.write(summary["code_quality"])
        strengths = summary.get("strengths", [])
        concerns = summary.get("potential_concerns", [])
        good_col, concern_col = st.columns(2)
        with good_col:
            st.markdown("**Strengths**")
            if strengths:
                for item in strengths:
                    st.markdown(f"- {item}")
            else:
                st.caption("No specific strengths were returned.")
        with concern_col:
            st.markdown("**Potential concerns**")
            if concerns:
                for item in concerns:
                    st.markdown(f"- {item}")
            else:
                st.caption("No specific concerns were returned.")
        if summary.get("evidence"):
            st.caption("Evidence reviewed: " + " · ".join(summary["evidence"]))
        st.caption("Scope: " + summary.get("limitations", "AI assessment based on repository metadata and sampled files."))

    with right:
        st.markdown('<p class="section-label">Language breakdown</p>', unsafe_allow_html=True)
        if languages and language_total:
            language_frame = pd.DataFrame(
                [
                    {"Language": name, "Share (%)": round(size * 100 / language_total, 1), "Bytes": size}
                    for name, size in sorted(languages.items(), key=lambda item: item[1], reverse=True)
                ]
            )
            st.bar_chart(language_frame, x="Language", y="Share (%)", horizontal=True, height=300)
            st.dataframe(
                language_frame[["Language", "Share (%)"]],
                hide_index=True,
                use_container_width=True,
            )
        else:
            st.info("GitHub did not report language data for this repository.")

        st.markdown('<p class="section-label">Repository details</p>', unsafe_allow_html=True)
        with st.container(border=True):
            detail_cols = st.columns(2)
            detail_cols[0].caption("Default branch")
            detail_cols[0].write(repo["default_branch"])
            detail_cols[1].caption("License")
            detail_cols[1].write(repo.get("license") or "Not specified")
            detail_cols[0].caption("Created")
            detail_cols[0].write(_format_date(repo.get("created_at")))
            detail_cols[1].caption("Last updated")
            detail_cols[1].write(_format_date(repo.get("updated_at")))

    st.write("")
    st.markdown('<p class="section-label">Recent commits</p>', unsafe_allow_html=True)
    commits = analysis.get("recent_commits", [])
    if commits:
        for commit in commits:
            with st.container(border=True):
                commit_cols = st.columns([4, 1], vertical_alignment="center")
                commit_cols[0].write(commit["message"])
                commit_cols[0].caption(f"{commit['short_sha']} · {commit['author']}")
                commit_cols[1].caption(_format_date(commit.get("committed_at")))
                st.link_button("Open commit", commit["url"])
    else:
        st.info("No recent commits were returned.")

    analyzed_files = analysis.get("analyzed_files", [])
    with st.expander(f"Analysis scope · {len(analyzed_files)} source files sampled"):
        if analyzed_files:
            st.code("\n".join(analyzed_files), language="text")
        else:
            st.write("The repository did not contain source files that matched the sample rules.")

st.caption("AI summaries are based on public metadata and a limited source sample. Verify important conclusions against the repository itself.")
