
#========mod_op_app.py======================

import os
import sys
try:
    from dotenv import load_dotenv
except ImportError:
    load_dotenv = None
import streamlit as st

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
APP_ROOT = os.path.abspath(os.path.join(BASE_DIR, ".."))

for path in (APP_ROOT, BASE_DIR):
    if os.path.isdir(path) and path not in sys.path:
        sys.path.insert(0, path)

if load_dotenv is not None:
    load_dotenv(os.path.join(APP_ROOT, ".env"))

from pages.portal_operator import render_portal_operator

st.set_page_config(
    page_title="NexInd — Portal Operator Mașină",
    page_icon="👷",
    layout="centered",
    initial_sidebar_state="collapsed",
)

st.markdown(
    """
    <style>
        [data-testid="stSidebar"],
        [data-testid="stSidebarCollapsedControl"],
        [data-testid="collapsedControl"] {
            display: none !important;
        }
        .block-container {
            padding-top: 1.4rem;
            padding-bottom: 2rem;
            max-width: 780px;
        }
    </style>
    """,
    unsafe_allow_html=True,
)


def main() -> None:
    render_portal_operator()


if __name__ == "__main__":
    main()