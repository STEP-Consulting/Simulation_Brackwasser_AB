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
            format_func=lambda x: "NF-Zulauf" if x == "zulauf" else "NF-Permeat",
            key="bw_nf_energie_basis",
            disabled=not aktiv["nf"],
        )

    with st.expander("FCDI – kapazitive Deionisation", expanded=aktiv["fcdi"]):
        y_fcdi = st.slider(
            "FCDI-Ausbeute (%)",
            min_value=50.0,
            max_value=83.4,
            value=_clamp(p_default["y_fcdi"], 50.0, 83.4),
            step=0.5,
            key="bw_y_fcdi",
            disabled=not aktiv["fcdi"],
        )
        st.caption("Messbereich FCDI: 50,0–83,4 % Ausbeute")

    with st.expander("Energie, Bilanzierung und Modell", expanded=False):
        eta_default_pct = int(round(_clamp(float(p_default["eta_pumpe"]) * 100.0, 60.0, 80.0)))
        eta_pumpe = (
            st.slider(
                "Pumpenwirkungsgrad (%)",
                min_value=60,
                max_value=80,
                value=eta_default_pct,
                step=1,
                key="bw_eta_pumpe",
            )
            / 100.0
        )
        strompreis = st.number_input(
            "Strompreis (€/kWh)",
            min_value=0.0,
            max_value=10.0,
            value=float(p_default["strompreis"]),
            step=0.01,
            format="%.3f",
            key="bw_strompreis",
        )
        bilanz_modus = st.selectbox(
            "Bilanzierungsmodus",
            ["korrekt", "excel"],
            format_func=lambda x: (
                "Physikalisch konsistent" if x == "korrekt" else "Excel-Nachrechnung"
            ),
            key="bw_bilanz_modus",
        )
        range_modus = st.selectbox(
            "Umgang mit Modellgrenzen",
            ["extrapolieren", "streng"],
            format_func=lambda x: (
                "Extrapolation mit Warnung"
                if x == "extrapolieren"
                else "Streng – außerhalb nicht berechnen"
            ),
            key="bw_range_modus",
        )


# ============================================================
# 6. PARAMETER, BERECHNUNG & PROZESSFLIESSBILD
# ============================================================

p_basis = dict(p_default)
p_basis.update(
    {
        "variante": variante,
        "v_feed": float(v_feed),
        "tds_feed": float(tds_feed),
        "so4_feed": float(so4_feed),
        "y_uo": float(y_uo),
        "y_nf": float(y_nf),
        "p_nf": float(p_nf),
        "nf_perm_produkt_anteil": float(nf_perm_prod_anteil),
        "y_fcdi": float(y_fcdi),
        "eta_pumpe": float(eta_pumpe),
        "nf_modul": nf_modul,
        "nf_energie_basis": nf_energie_basis,
        "strompreis": float(strompreis),
        "bilanz_modus": bilanz_modus,
        "range_modus": range_modus,
    }
)

p_einzel = sim.mit_variante(p_basis, variante)
res, fehler = sichere_berechnung(p_einzel)

if fehler or not isinstance(res, dict):
    st.error(f"Die Simulation konnte nicht berechnet werden: {fehler or 'Unbekannter Fehler'}")
    st.stop()

kenn = res.get("kenn") if isinstance(res.get("kenn"), dict) else {}
df = res.get("df") if isinstance(res.get("df"), pd.DataFrame) else pd.DataFrame()
e_spez = kenn.get("e_spez") if isinstance(kenn.get("e_spez"), dict) else {}

st.subheader("Prozessfließbild · " + variante)
try:
    svg_code = prozess_svg(res)
    st.image(svg_code, width="stretch")
except (KeyError, ValueError, TypeError, IndexError) as exc:
    st.info(f"Fließbild konnte nicht gezeichnet werden: {exc}")

st.divider()
        continue
    if "fehler" in eintrag:
        fehler_meldungen.append(f"**{var_name}:** {eintrag['fehler']}")
        continue
    for w in eintrag.get("warnungen") or []:
        w_str = str(w)
        if var_name == variante:
            if w_str not in eigene_warnungen:
                eigene_warnungen.append(w_str)
        else:
            andere_warnungen.append(f"{var_name}: {w_str}")

eigene_warnungen = list(dict.fromkeys(eigene_warnungen))
andere_warnungen = list(dict.fromkeys(andere_warnungen))

for f in fehler_meldungen:
    st.error(f)

if eigene_warnungen:
    with st.expander(f"Hinweise zur gewählten Variante ({len(eigene_warnungen)})", expanded=True):
        for w in eigene_warnungen:
            st.write(f"- {w}")

if andere_warnungen:
    with st.expander(f"Hinweise zu weiteren Vergleichsvarianten ({len(andere_warnungen)})", expanded=False):
        for w in andere_warnungen:
            st.write(f"- {w}")

spez_kosten_eur = hole_spez_kosten_eur_m3(kenn, strompreis)
spez_kosten_ct = _safe_float(kenn.get("energiekosten_ct_m3"), default=np.nan)

c1, c2, c3, c4 = st.columns(4)
metric_safe(c1, "Ausbeute gesamt", fmt_de(kenn.get("ausbeute"), 1), "%")
metric_safe(c2, "Produkt-TDS", fmt_de(kenn.get("tds_produkt"), 1), "mg/L")
metric_safe(c3, "Spez. Energie", fmt_de(e_spez.get("gesamt"), 2), "kWh/m³")
metric_safe(c4, "Stromkosten", fmt_de(spez_kosten_eur, 2), "€/m³")

st.divider()

tab1, tab2 = st.tabs(["Stoffbilanz & Diagramme", "Varianten- & Stufenvergleich"])

with tab1:
    st.subheader("Stoffbilanz")
    if isinstance(df, pd.DataFrame) and not df.empty:
        df_anzeige = format_dataframe(
            df,
            ["Volumenstrom (m³/h)", "TDS (mg/L)", "Sulfat (mg/L)", "TDS-Fracht (g/h)"],
            stellen=2,
        )
        st.dataframe(df_anzeige, width="stretch", hide_index=True)
        st.download_button(
            label="Stoffbilanz als CSV herunterladen",
            data=csv_export(df),
            file_name=f"stoffbilanz_{variante.replace(' ', '_')}.csv",
            mime="text/csv",
        )
    else:
        st.info("Keine Stoffbilanz-Tabelle verfügbar.")

    st.subheader("Diagramme der Stoffströme")
    col_ch1, col_ch2 = st.columns(2)
    fig_vol = baue_volumenstrom_chart(df)
    fig_konz = baue_konzentrations_chart(df)

    with col_ch1:
        if fig_vol is not None:
            st.plotly_chart(fig_vol, width="stretch")
        else:
            st.info("Kein Volumenstrom-Diagramm verfügbar.")

    with col_ch2:
        if fig_konz is not None:
            st.plotly_chart(fig_konz, width="stretch")
        else:
            st.info("Kein Konzentrations-Diagramm verfügbar.")

    with st.expander("Weitere Kennzahlen & Energieaufteilung", expanded=False):
        k1, k2, k3 = st.columns(3)
        metric_safe(k1, "TDS-Rückhalt gesamt", fmt_de(kenn.get("rueckhalt_gesamt"), 1), "%")
        metric_safe(k2, "Sulfat-Rückhalt gesamt", fmt_de(kenn.get("rueckhalt_so4_gesamt"), 1), "%")
        metric_safe(k3, "Sole-Volumenstrom", fmt_de(kenn.get("v_sole"), 2), "m³/h")

        e1, e2, e3 = st.columns(3)
        metric_safe(e1, "Spez. Energie UO", fmt_de(e_spez.get("UO"), 2), "kWh/m³")
        metric_safe(e2, "Spez. Energie NF", fmt_de(e_spez.get("NF"), 2), "kWh/m³")
        metric_safe(e3, "Spez. Energie FCDI", fmt_de(e_spez.get("FCDI"), 2), "kWh/m³")

with tab2:
    st.subheader("Stufenvergleich")
    stufen_df = stufenvergleich(vergleich, vergleich_df)
    if isinstance(stufen_df, pd.DataFrame) and not stufen_df.empty:
        stufen_anzeige = format_dataframe(
            stufen_df,
            [
                "SEC (kWh/m³)",
                "TDS-Rückhalt (%)",
                "Sulfat-Rückhalt (%)",
                "Ausbeute (%)",
                "Produkt-TDS (mg/L)",
                "Stromkosten (€/m³)",
            ],
            stellen=2,
        )
        st.dataframe(stufen_anzeige, width="stretch", hide_index=True)
    else:
        st.info("Kein Stufenvergleich verfügbar.")

    st.subheader("Variantenvergleich: Ausbeute & Stromkosten")
    if isinstance(vergleich_df, pd.DataFrame) and not vergleich_df.empty:
        fig_var = baue_varianten_chart(vergleich_df)
        if fig_var is not None:
            st.plotly_chart(fig_var, width="stretch")
        else:
            st.info("Kein Varianten-Diagramm verfügbar.")
    else:
        st.info("Kein Variantenvergleich verfügbar.")
