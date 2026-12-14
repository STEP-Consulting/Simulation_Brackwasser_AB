# -*- coding: utf-8 -*-
"""
Streamlit-App: Brackwasserentsalzung

Benötigte Dateien:
    app.py
    simulation.py

Start:
    streamlit run app.py
"""

from html import escape
import hmac
import os

import numpy as np
import pandas as pd
import plotly.express as px
import plotly.graph_objects as go
from plotly.subplots import make_subplots
import streamlit as st

import simulation as sim


# ============================================================
# 1. SEITENKONFIGURATION UND DESIGN
# ============================================================

st.set_page_config(
    page_title="Brackwasserentsalzung",
    page_icon="🌊",
    layout="wide",
    initial_sidebar_state="expanded",
)

st.markdown(
    """
    <style>
    @import url('https://fonts.googleapis.com/css2?family=DM+Sans:wght@400;500;600;700&display=swap');

    :root {
        --primary: #176B87;
        --primary-light: #E8F3F7;
        --accent: #38A3A5;
        --background: #FFFFFF;
        --surface: #FFFFFF;
        --border: #E2E9ED;
        --text: #20313B;
        --muted: #71818A;
    }

    html, body, [class*="css"] {
        font-family: 'DM Sans', sans-serif;
    }

    .stApp {
        background: var(--background);
        color: var(--text);
    }

    .block-container {
        max-width: 1500px;
        padding-top: 3rem;
        padding-bottom: 3rem;
    }

.page-header {padding:16px 22px;background:linear-gradient(110deg,#eaf6f6,#f3f8fc);
            color:#345365;border-radius:12px;margin-bottom:6px}
.page-header h1 {color:#153b50;font-size:1.9rem;letter-spacing:-.03em;padding:4px 0}
.page-header small {color:#146e71;letter-spacing:.11em;font-weight:700}

    
    @media (max-width: 768px) {
        .block-container {
            padding-top: 3rem;
        }

        .page-header {
            padding: 19px;
        }

        .page-header h1 {
            font-size: 1.6rem;
        }
    }
    </style>
    """,
    unsafe_allow_html=True,
)


# ============================================================
# 2. HILFSFUNKTIONEN, SVG-FALLBACK & CACHING
# ============================================================
