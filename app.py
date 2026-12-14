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

    .page-header {
        padding: 16px 22px;
        background: linear-gradient(110deg, #eaf6f6, #f3f8fc);
        color: #345365;
        border-radius: 12px;
        margin-bottom: 6px;
    }

    .page-header h1 {
        color: #153b50;
        font-size: 1.9rem;
        letter-spacing: -0.03em;
        padding: 4px 0;
    }

    .page-header small {
        color: #146e71;
        letter-spacing: 0.11em;
        font-weight: 700;
    }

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


def hole_passwort():
    """Passwort aus Streamlit Secrets oder Umgebungsvariable lesen."""
    try:
        pw = st.secrets.get("password")
        if pw:
            return str(pw)
    except Exception:
        pass
    return os.environ.get("APP_PASSWORD")


def check_password():
    """Passwortschutz."""
    if st.session_state.get("password_correct", False):
        return True

    soll = hole_passwort()
    st.title("Brackwasserentsalzung")
    st.subheader("Passwortgeschützter Bereich")

    if not soll:
        st.error(
            "Es wurde kein Passwort konfiguriert. "
            "Bitte password in .streamlit/secrets.toml "
            "oder APP_PASSWORD als Umgebungsvariable setzen."
        )
        return False

    with st.form("login_form"):
        pwd = st.text_input("Passwort", type="password")
        submitted = st.form_submit_button("Anmelden", use_container_width=True)

    if submitted:
        if hmac.compare_digest(pwd.encode("utf-8"), soll.encode("utf-8")):
            st.session_state["password_correct"] = True
            st.rerun()
        else:
            st.error("Das Passwort ist nicht korrekt.")

    return False


def fmt_de(value, stellen=2):
    """Deutsches Zahlenformat."""
    if value is None:
        return "–"
    try:
        num = float(value)
        if not np.isfinite(num):
            return "–"
        return (
            f"{num:,.{stellen}f}"
            .replace(",", "X")
            .replace(".", ",")
            .replace("X", ".")
        )
    except (TypeError, ValueError):
        return "–"


def _safe_float(value, default=0.0):
    """Wandelt einen Wert sicher in float um."""
    if value is None:
        return default
    try:
        val = float(value)
        return val if np.isfinite(val) else default
    except (TypeError, ValueError):
        return default


def prozess_svg(res):
    """Klassisches Fließbild mit den aktuellen Werten der Stoffbilanz."""
    p = res["parameter"]
    nf, fcdi = p["nf"], p["fcdi"]
    anteil = p["nf_perm_produkt_anteil"]
    ruecklauf = nf and anteil < 100
    beimischung = nf and anteil > 0
    daten = {
        name.split()[0]: (q, tds, sulfat)
        for name, q, tds, sulfat in res["df"].iloc[:, :4].itertuples(index=False, name=None)
    }
    teile = []
    dunkel = "#142939"

    def text(x, y, wert, groesse=16, gewicht=400, anker="start", farbe=dunkel):
        teile.append(
            f'<text x="{x}" y="{y + groesse * 0.34}" font-size="{groesse}" '
            f'font-weight="{gewicht}" text-anchor="{anker}" fill="{farbe}">'
            f"{escape(str(wert))}</text>"
        )

    def strom(x, y, nr, titel):
        text(x, y, titel, 19, 700)
        for i, (name, wert, einheit) in enumerate(
            zip(("Volumenstrom", "TDS", "Sulfat"), daten[nr], ("m³/h", "mg/L", "mg/L"))
        ):
            zeile = y + 28 + 24 * i
            zahl = "< 0,01" if 0 < wert < 0.005 else fmt_de(wert, 2)
            text(x, zeile, name, 16, farbe="#536877")
            text(x + 174, zeile, zahl, 17 if len(zahl) <= 8 else 14, 600, "end")
            text(x + 182, zeile, einheit, 16, farbe="#536877")

    def stufe(x, y, name, beschreibung, info):
        teile.append(
            f'<rect x="{x - 80}" y="{y - 45}" width="160" height="90" rx="8" '
            'fill="white" stroke="#151d22" stroke-width="1.8"/>'
        )
        text(x, y - 20, name, 22, 700, "middle")
        text(x, y + 4, beschreibung, 15, 400, "middle")
        text(x, y + 26, info, 15, 400, "middle")

    def leitung(pfad, gestrichelt=False):
        stil = ' stroke-dasharray="7 5"' if gestrichelt else ""
        teile.append(
            f'<path d="{pfad}" fill="none" stroke="{dunkel}" stroke-width="2"{stil}/>'
        )

    def pfeil(x, y, oben=False):
        spitze = "l-5 11 h10 Z" if oben else "l-10 -4 v8 Z"
        teile.append(f'<path d="M{x} {y} {spitze}"/>')

    def knoten(x, y):
        teile.append(f'<circle cx="{x}" cy="{y}" r="5"/>')

    # Die Produktleitung nimmt das UO-Permeat und ggf. weitere Teilströme auf.
    strom(25, 139, "1", "Rohwasser")
    leitung("M265 177 H328")
    pfeil(328, 177)
    stufe(408, 177, "UO", "Umkehrosmose", "Ausbeute " + fmt_de(p["y_uo"], 0) + " %")
    leitung("M488 177 H1306")
    pfeil(1306, 177)
    if fcdi or beimischung:
        strom(591, 32, "3", "UO-Permeat")
    strom(1323, 139, "P", "Produkt" if fcdi or beimischung else "UO-Permeat / Produkt")

    if nf:
        leitung("M408 222 V442 Q408 458 424 458 H714")
        pfeil(714, 458)
        strom(455, 343, "4", "UO-Konzentrat")
        stufe(
            794,
            458,
            "NF",
            "Nanofiltration",
            f'Modul {p["nf_modul"]} · {fmt_de(p["p_nf"], 1)} bar',
        )
        ende = 1090 if fcdi else 1306
        leitung(f"M794 413 V373 Q794 357 810 357 H{ende}")
        pfeil(ende, 357)
        if fcdi:
            strom(760 if beimischung else 808, 243, "6", "NF-Konzentrat")
        else:
            strom(1323, 319, "B", "NF-Konzentrat")

        leitung("M874 458 H922")
        pfeil(899, 458)
        if ruecklauf:
            strom(277, 32, "2", "UO-Zulauf")
            strom(954, 468, "5a", "NF-Permeat (Rückführung)")
            leitung(
                "M922 458 Q938 458 938 474 V520 Q938 536 922 536 H309 "
                "Q293 536 293 520 V184",
                gestrichelt=True,
            )
            pfeil(293, 182, oben=True)
            knoten(293, 177)
        if beimischung:
            # Leitungsbrücke ohne Mischpunkt über dem NF-Konzentrat.
            strom(906, 32, "5b", "NF-Permeat (Produkt)")
            leitung(
                "M922 458 H997 Q1013 458 1013 442 V368 "
                "C1030 368 1030 346 1013 346 V177"
            )
            teile.append(
                '<path d="M1013 368 C1030 368 1030 346 1013 346" '
                'stroke="white" stroke-width="8" fill="none"/>'
            )
            leitung("M1013 368 C1030 368 1030 346 1013 346")
            pfeil(1013, 189, oben=True)
            knoten(1013, 177)
        if ruecklauf:
            knoten(922, 458)
    else:
        ende = 1090 if fcdi else 1306
        leitung(f"M408 222 V341 Q408 357 424 357 H{ende}")
        pfeil(ende, 357)
        if fcdi:
            strom(575, 243, "4", "UO-Konzentrat")
        else:
            strom(1323, 319, "B", "UO-Konzentrat")

    if fcdi:
        stufe(
            1170,
            357,
            "FCDI",
            "Kapazitive Entsalzung",
            "Ausbeute " + fmt_de(p["y_fcdi"], 0) + " %",
        )
        strom(1050, 211, "7", "FCDI-Diluat")
        leitung("M1250 357 H1265 Q1281 357 1281 341 V177")
        pfeil(1270, 357)
        knoten(1281, 177)
        leitung("M1170 402 V422 Q1170 438 1186 438 H1306")
        pfeil(1306, 438)
        strom(1323, 400, "B", "FCDI-Konzentrat")

    oben = 0 if nf or fcdi else 70
    unten = 580 if ruecklauf else 513 if nf or fcdi else 430
    return (
        f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 {oben} 1570 {unten - oben}" '
        f'role="img" aria-label="Prozessfließbild {escape(p["variante"])}" '
        f'font-family="Segoe UI, Arial, sans-serif" fill="{dunkel}">'
        '<rect width="1570" height="580" fill="white"/>'
        + "".join(teile)
        + "</svg>"
    )


def metric_safe(container, label, value, unit=""):
    """Kennzahl sicher anzeigen."""
    container.metric(label, f"{value} {unit}".strip())


def csv_export(df):
    """CSV-Datei mit deutschem Zahlenformat erzeugen."""
    return df.to_csv(index=False, sep=";", decimal=",").encode("utf-8-sig")


def aktive_stufen(variante):
    """Ermitteln, welche Verfahrensstufen aktiv sind."""
    p = sim.mit_variante(sim.standard_parameter(), variante)
    if not isinstance(p, dict):
        p = {}
    return {
        "uo": True,
        "nf": bool(p.get("nf", False)),
        "fcdi": bool(p.get("fcdi", False)),
    }


@st.cache_data(show_spinner=False)
def simuliere_cached(parameter_tuple):
    """Gecachte Berechnung über ein serialisierbares Tupel."""
    return sim.simuliere(dict(parameter_tuple))


def sichere_berechnung(parameter):
    """Simulation mit Typ- und Fehlerprüfung."""
    if not isinstance(parameter, dict):
        return None, "Ungültiger Parametersatz (kein Dictionary)."
    try:
        param_key = tuple(sorted(parameter.items()))
        ergebnis = simuliere_cached(param_key)
        if not isinstance(ergebnis, dict):
            return None, "Der Rechenkern hat kein gültiges Ergebnis-Dictionary geliefert."
        if "kenn" not in ergebnis or "df" not in ergebnis:
            return None, "Das Ergebnis enthält nicht die erwarteten Schlüssel ('kenn', 'df')."
        return ergebnis, None
    except Exception as exc:
        return None, str(exc)


def normalisiere_vergleich(rohdaten):
    """Stellt sicher, dass der Variantenvergleich immer als Dict[str, dict] vorliegt."""
    if isinstance(rohdaten, dict):
        sauber = {}
        for var_name, eintrag in rohdaten.items():
            if isinstance(eintrag, dict):
                sauber[str(var_name)] = eintrag
            else:
                sauber[str(var_name)] = {
                    "fehler": f"Ungültiger Varianteneintrag vom Typ '{type(eintrag).__name__}'.",
                    "warnungen": [f"Ungültiger Varianteneintrag für '{var_name}'."],
                }
        return sauber

    if isinstance(rohdaten, (list, tuple)):
        sauber = {}
        for idx, eintrag in enumerate(rohdaten):
            if isinstance(eintrag, dict) and "Variante" in eintrag:
                sauber[str(eintrag["Variante"])] = eintrag
            elif (
                isinstance(eintrag, (list, tuple))
                and len(eintrag) == 2
                and isinstance(eintrag[1], dict)
            ):
                sauber[str(eintrag[0])] = eintrag[1]
            else:
                sauber[f"Eintrag_{idx}"] = {
                    "fehler": "Listeneintrag konnte nicht als Variante erkannt werden.",
                    "warnungen": [],
                }
        return sauber

    return {}


@st.cache_data(show_spinner=False)
def berechne_vergleich_cached(basis_tuple, varianten_namen):
    """Varianten einzeln berechnen und immer ein sicheres Dict zurückgeben."""
    basis = dict(basis_tuple)
    ergebnisse = {}
    for name in varianten_namen:
        p_variante = sim.mit_variante(basis, name)
        ergebnis, fehler = sichere_berechnung(p_variante)
        if ergebnis is not None:
            ergebnisse[str(name)] = ergebnis
        else:
            ergebnisse[str(name)] = {
                "fehler": fehler or "Unbekannter Fehler",
                "warnungen": [fehler or "Unbekannter Fehler"],
            }
    return ergebnisse


def sichere_vergleich(parameter):
    """Öffentlicher Einstieg für den Variantenvergleich mit Typ-Garantie."""
    if not isinstance(parameter, dict):
        return {}
    varianten_dict = getattr(sim, "VARIANTEN", None)
    if not isinstance(varianten_dict, dict):
        return {}
    basis_key = tuple(sorted(parameter.items()))
    varianten_namen = tuple(varianten_dict.keys())
    roh = berechne_vergleich_cached(basis_key, varianten_namen)
    return normalisiere_vergleich(roh)


def format_dataframe(df, spalten, stellen=2):
    """Numerische Tabellenspalten lesbar formatieren."""
    if not isinstance(df, pd.DataFrame):
        return pd.DataFrame()
    result = df.copy()
    for col in spalten:
        if col in result.columns:
            result[col] = result[col].map(
                lambda x: fmt_de(x, stellen) if pd.notna(x) else "–"
            )
    return result


def finde_wert(mapping, kandidaten):
    """Sucht den ersten vorhandenen, nicht-leeren Wert in einem Dict."""
    if not isinstance(mapping, dict):
        return None
    for key in kandidaten:
        if key in mapping and mapping[key] is not None:
            return mapping[key]
    return None


def hole_spez_kosten_eur_m3(kenn_dict, strompreis_val=None):
    """Gibt spezifische Energiekosten in €/m³ zurück (aus energiekosten_ct_m3 oder e_spez * Strompreis)."""
    if not isinstance(kenn_dict, dict):
        return np.nan

    ct_wert = kenn_dict.get("energiekosten_ct_m3")
    if ct_wert is not None:
        val = _safe_float(ct_wert, default=np.nan)
        return val / 100.0 if np.isfinite(val) else np.nan

    e_spez = kenn_dict.get("e_spez")
    if isinstance(e_spez, dict) and e_spez.get("gesamt") is not None and strompreis_val is not None:
        sec = _safe_float(e_spez.get("gesamt"), default=np.nan)
        preis = _safe_float(strompreis_val, default=np.nan)
        if np.isfinite(sec) and np.isfinite(preis):
            return sec * preis

    return np.nan


def vergleiche_als_dataframe(vergleich_daten):
    """Wandelt einen abgesicherten Variantenvergleich in ein DataFrame um."""
    gesichert = normalisiere_vergleich(vergleich_daten)
    zeilen = []
    for var_name, eintrag in gesichert.items():
        if not isinstance(eintrag, dict):
            continue
        if "fehler" in eintrag:
            zeilen.append({"Variante": var_name, "Status": f"Fehler: {eintrag['fehler']}"})
            continue
        k = eintrag.get("kenn") if isinstance(eintrag.get("kenn"), dict) else {}
        e_spez = k.get("e_spez") if isinstance(k.get("e_spez"), dict) else {}
        var_preis = (
            eintrag.get("parameter", {}).get("strompreis")
            if isinstance(eintrag.get("parameter"), dict)
            else None
        )
        zeilen.append(
            {
                "Variante": var_name,
                "Status": "OK",
                "Ausbeute (%)": finde_wert(k, ["ausbeute", "ausbeute_gesamt_pct"]),
                "Produkt-TDS (mg/L)": finde_wert(k, ["tds_produkt", "produkt_tds_mg_l"]),
                "TDS-Rückhalt (%)": k.get("rueckhalt_gesamt"),
                "Sulfat-Rückhalt (%)": k.get("rueckhalt_so4_gesamt"),
                "Spez. Energie (kWh/m³)": finde_wert(
                    k, ["sec_kwh_m3", "spez_energie_kwh_m3", "sec"]
                )
                or e_spez.get("gesamt"),
                "Stromkosten (€/m³)": hole_spez_kosten_eur_m3(k, var_preis),
            }
        )
    return pd.DataFrame(zeilen)


def stufenvergleich(vergleich, gesamtwerte):
    """Stufen auf ihren eigenen Zulauf und Reinwasserstrom beziehen."""
    zeilen = []
    for gesamt in gesamtwerte.to_dict("records"):
        name = gesamt["Variante"]
        if gesamt["Status"] != "OK":
            zeilen.append({**gesamt, "Stufe": "Gesamt"})
            continue
        res = vergleich[name]
        p, k = res["parameter"], res["kenn"]
        stroeme = {
            label.split()[0]: (q, tds, so4)
            for label, q, tds, so4 in res["df"].iloc[:, :4].itertuples(index=False, name=None)
        }

        def stufe(titel, zulauf, produkt, leistung, zusatz=0.0):
            q_in, tds_in, so4_in = stroeme[zulauf]
            q, tds, so4 = stroeme[produkt]
            q += zusatz
            sec = leistung / q if q > 0 else np.nan
            zeilen.append(
                {
                    "Variante": name,
                    "Stufe": titel,
                    "Status": "OK",
                    "Spez. Energie (kWh/m³)": sec,
                    "TDS-Rückhalt (%)": 100 * (1 - tds / tds_in) if tds_in > 0 else np.nan,
                    "Sulfat-Rückhalt (%)": 100 * (1 - so4 / so4_in) if so4_in > 0 else np.nan,
                    "Ausbeute (%)": 100 * q / q_in if q_in > 0 else np.nan,
                    "Produkt-TDS (mg/L)": tds,
                    "Stromkosten (€/m³)": sec * p["strompreis"],
                }
            )

        stufe("UO", "2", "3", k["p_uo_kw"])
        if p["nf"]:
            # Beide Teilströme stammen aus demselben NF-Permeat.
            stufe("NF", "4", "5a", k["p_nf_kw"], stroeme["5b"][0])
        if p["fcdi"]:
            stufe("FCDI", "6" if p["nf"] else "4", "7", k["p_fcdi_kw"])
        zeilen.append({**gesamt, "Stufe": "Gesamt"})

    spalten = [
        "Variante",
        "Stufe",
        "Spez. Energie (kWh/m³)",
        "TDS-Rückhalt (%)",
        "Sulfat-Rückhalt (%)",
        "Ausbeute (%)",
        "Produkt-TDS (mg/L)",
        "Stromkosten (€/m³)",
    ]
    if any(z["Status"] != "OK" for z in zeilen):
        spalten.append("Status")
    return pd.DataFrame(zeilen, columns=spalten).rename(
        columns={"Spez. Energie (kWh/m³)": "SEC (kWh/m³)"}
    )


def _finde_x_spalte(df, num_cols):
    for cand in ("Strom", "Stoffstrom", "Stream", "Bezeichnung", "Name", "Stufe"):
        if cand in df.columns:
            return cand
    cat_cols = [c for c in df.columns if c not in num_cols]
    return cat_cols[0] if cat_cols else None


def _waehle_spalten(df, num_cols, schluesselwoerter):
    treffer = []
    for col in num_cols:
        low = str(col).lower()
        if "fracht" in low:
            continue
        if any(kw in low for kw in schluesselwoerter):
            treffer.append(col)
    return treffer


def baue_volumenstrom_chart(dataframe):
    """Erstellt ein Diagramm für Volumenströme (ohne Fracht oder Konzentrationen)."""
    if not isinstance(dataframe, pd.DataFrame) or dataframe.empty:
        return None
    num_cols = list(dataframe.select_dtypes(include=[np.number]).columns)
    vol_cols = _waehle_spalten(dataframe, num_cols, ("volumenstrom", "m³/h", "m3/h"))
    if not vol_cols:
        return None

    x_col = _finde_x_spalte(dataframe, num_cols)
    fig = (
        px.bar(
            dataframe,
            x=x_col,
            y=vol_cols,
            barmode="group",
            title="Volumenströme der Stoffströme",
            labels={"value": "Volumenstrom (m³/h)", "variable": "Größe"},
        )
        if x_col
        else px.line(
            dataframe,
            y=vol_cols,
            markers=True,
            title="Volumenströme der Stoffströme",
            labels={"value": "Volumenstrom (m³/h)", "variable": "Größe"},
        )
    )
    fig.update_layout(
        plot_bgcolor="#FFFFFF",
        paper_bgcolor="#FFFFFF",
        margin=dict(t=45, r=20, b=35, l=20),
        legend_title_text="",
    )
    return fig


def baue_konzentrations_chart(dataframe):
    """Erstellt ein Diagramm für Konzentrationen (TDS, Sulfat usw., ohne Fracht)."""
    if not isinstance(dataframe, pd.DataFrame) or dataframe.empty:
        return None
    num_cols = list(dataframe.select_dtypes(include=[np.number]).columns)
    konz_cols = _waehle_spalten(
        dataframe, num_cols, ("tds", "sulfat", "so4", "konzentration", "mg/l")
    )
    if not konz_cols:
        return None

    x_col = _finde_x_spalte(dataframe, num_cols)
    fig = (
        px.bar(
            dataframe,
            x=x_col,
            y=konz_cols,
            barmode="group",
            title="Konzentrationen der Stoffströme",
            labels={"value": "Konzentration (mg/L)", "variable": "Parameter"},
        )
        if x_col
        else px.line(
            dataframe,
            y=konz_cols,
            markers=True,
            title="Konzentrationen der Stoffströme",
            labels={"value": "Konzentration (mg/L)", "variable": "Parameter"},
        )
    )
    fig.update_layout(
        plot_bgcolor="#FFFFFF",
        paper_bgcolor="#FFFFFF",
        margin=dict(t=45, r=20, b=35, l=20),
        legend_title_text="",
    )
    return fig



def baue_varianten_chart(vergleich_df):
    """Balkendiagramm: Ausbeute links, Stromkosten rechts."""

    if not isinstance(vergleich_df, pd.DataFrame) or vergleich_df.empty:
        return None

    if "Status" not in vergleich_df.columns or "Variante" not in vergleich_df.columns:
        return None

    # Nur erfolgreiche Varianten berücksichtigen
    ok_df = vergleich_df[
        vergleich_df["Status"] == "OK"
    ].copy()

    if ok_df.empty:
        return None

    # Nur Gesamtwerte verwenden, falls Stufen vorhanden sind
    if "Stufe" in ok_df.columns:
        gesamt_df = ok_df[
            ok_df["Stufe"].astype(str).str.strip().str.lower() == "gesamt"
        ].copy()

        if not gesamt_df.empty:
            ok_df = gesamt_df

    # Numerische Werte sicher umwandeln
    ok_df["Ausbeute (%)"] = pd.to_numeric(
        ok_df["Ausbeute (%)"], errors="coerce"
    )

    ok_df["Stromkosten (€/m³)"] = pd.to_numeric(
        ok_df["Stromkosten (€/m³)"], errors="coerce"
    )

    # Nur Varianten mit gültigen Werten
    ok_df = ok_df.dropna(
        subset=["Ausbeute (%)", "Stromkosten (€/m³)"]
    )

    # Doppelte Varianten vermeiden
    ok_df = ok_df.drop_duplicates(
        subset=["Variante"],
        keep="first"
    )

    if ok_df.empty:
        return None

    # Zwei Y-Achsen erstellen
    fig = make_subplots(
        specs=[[{"secondary_y": True}]]
    )

    # BALKEN 1: AUSBEUTE (LINKE Y-ACHSE)
    fig.add_trace(
        go.Bar(
            name="Ausbeute",
            x=ok_df["Variante"],
            y=ok_df["Ausbeute (%)"],
           marker_color="#2563A6",
            offsetgroup="ausbeute",
            hovertemplate=(
                "%{x}<br>"
                "Ausbeute: %{y:.2f} %"
                "<extra></extra>"
            ),
        ),
        secondary_y=False,
    )

    # BALKEN 2: STROMKOSTEN (RECHTE Y-ACHSE)
    fig.add_trace(
        go.Bar(
            name="Stromkosten",
            x=ok_df["Variante"],
            y=ok_df["Stromkosten (€/m³)"],
            marker_color="#8EC5E8",
            offsetgroup="stromkosten",
            hovertemplate=(
                "%{x}<br>"
                "Stromkosten: %{y:.3f} €/m³"
                "<extra></extra>"
            ),
        ),
        secondary_y=True,
    )

    # Layout
    fig.update_layout(
        barmode="group",
        title="Ausbeute und Stromkosten je Variante",
        plot_bgcolor="#FFFFFF",
        paper_bgcolor="#FFFFFF",
        height=500,
        margin=dict(t=70, r=80, b=70, l=80),
        legend=dict(
            orientation="h",
            y=1.12,
            x=0.5,
            xanchor="center",
        ),
    )

    # Linke Y-Achse
    fig.update_yaxes(
        title_text="Ausbeute (%)",
        secondary_y=False,
        rangemode="tozero",
    )

    # Rechte Y-Achse
    fig.update_yaxes(
        title_text="Stromkosten (€/m³)",
        secondary_y=True,
        rangemode="tozero",
    )

    fig.update_xaxes(
        title_text="Variante",
    )

    return fig


def _clamp(val, lo, hi):
    """Begrenzt einen Zahlenwert sicher auf [lo, hi]."""
    return max(lo, min(hi, float(val)))


# ============================================================
# 3. PASSWORTSCHUTZ
# ============================================================

if not check_password():
    st.stop()


# ============================================================
# 4. HEADER
# ============================================================

st.markdown(
    """
    <div class="page-header">
        <small>AIX-DEZI &nbsp; / &nbsp; STEP CONSULTING</small>
        <h1>Brackwasserentsalzung</h1>
        Vergleich der Umkehrosmose mit und ohne nachgeschaltete Nanofiltration (NF) und kapazitive Deionisation (FCDI)
    </div>
    """,
    unsafe_allow_html=True,
)


# ============================================================
# 5. SIDEBAR
# ============================================================

p_default = sim.standard_parameter()
varianten = list(sim.VARIANTEN.keys())

if p_default.get("variante") not in varianten:
    raise ValueError(
        "Die Standardvariante aus simulation.py ist nicht in "
        "sim.VARIANTEN enthalten."
    )


def reset_simulation_inputs():
    # Nur die Eingaben, nicht die Auswahl des Anlagenkonzepts, zuruecksetzen.
    defaults = sim.standard_parameter()
    for name in (
        "v_feed", "tds_feed", "so4_feed", "y_uo", "p_nf", "y_nf",
        "nf_modul", "nf_energie_basis", "y_fcdi", "strompreis",
        "bilanz_modus", "range_modus",
    ):
        st.session_state["bw_" + name] = defaults[name]
    st.session_state["bw_nf_perm_prod_anteil"] = defaults["nf_perm_produkt_anteil"]
    st.session_state["bw_eta_pumpe"] = round(defaults["eta_pumpe"] * 100)


with st.sidebar:
    st.header("Simulationseingaben")
    st.button(
        "Standardwerte wiederherstellen",
        on_click=reset_simulation_inputs,
        use_container_width=True,
    )

    st.subheader("Anlagenkonzept")
    variante = st.selectbox(
        "Anlagenvariante",
        varianten,
        index=varianten.index(p_default["variante"]),
        key="bw_variante",
    )

    aktiv = aktive_stufen(variante)
    st.caption(
        "Aktive Stufen: "
        + " · ".join(
            name
            for name, ist_aktiv in [
                ("UO", aktiv["uo"]),
                ("NF", aktiv["nf"]),
                ("FCDI", aktiv["fcdi"]),
            ]
            if ist_aktiv
        )
    )

    st.subheader("Rohwasser")
    v_feed = st.number_input(
        "Rohwasser-Volumenstrom (m³/h)",
        min_value=0.1,
        max_value=10000.0,
        value=float(p_default["v_feed"]),
        step=0.5,
        key="bw_v_feed",
    )
    tds_feed = st.number_input(
        "Rohwasser-TDS (mg/L)",
        min_value=1.0,
        max_value=100000.0,
        value=float(p_default["tds_feed"]),
        step=100.0,
        key="bw_tds_feed",
    )
    so4_feed = st.number_input(
        "Rohwasser-Sulfat (mg/L)",
        min_value=0.0,
        max_value=100000.0,
        value=float(p_default["so4_feed"]),
        step=25.0,
        key="bw_so4_feed",
    )

    with st.expander("UO – Umkehrosmose", expanded=True):
        y_uo = st.slider(
            "UO-Ausbeute (%)",
            min_value=45.0,
            max_value=95.0,
            value=_clamp(p_default["y_uo"], 45.0, 95.0),
            step=1.0,
            key="bw_y_uo",
        )

    with st.expander("NF – Nanofiltration", expanded=aktiv["nf"]):
        p_nf = st.number_input(
            "NF-Zulaufdruck (bar)",
            min_value=6.0,
            max_value=12.0,
            value=_clamp(p_default["p_nf"], 6.0, 12.0),
            step=0.5,
            key="bw_p_nf",
            disabled=not aktiv["nf"],
        )
        y_nf = st.slider(
            "NF-Ausbeute (%)",
            min_value=45.0,
            max_value=95.0,
            value=_clamp(p_default["y_nf"], 45.0, 95.0),
            step=1.0,
            key="bw_y_nf",
            disabled=not aktiv["nf"],
        )
        nf_perm_prod_anteil = st.slider(
            "NF-Permeat im Produktstrom (%)",
            min_value=0.0,
            max_value=100.0,
            value=_clamp(p_default.get("nf_perm_produkt_anteil", 0.0), 0.0, 100.0),
            step=5.0,
            key="bw_nf_perm_prod_anteil",
            disabled=not aktiv["nf"],
        )
        nf_modul = st.selectbox(
            "NF-Modul / Regression",
            ["A", "B"],
            index=0 if p_default.get("nf_modul", "A") == "A" else 1,
            key="bw_nf_modul",
            disabled=not aktiv["nf"],
        )
        nf_energie_basis = st.selectbox(
            "Bezugsbasis NF-Energie",
            ["zulauf", "permeat"],
            index=["zulauf", "permeat"].index(p_default.get("nf_energie_basis", "zulauf")),
            format_func=lambda x: "NF-Zulauf" if x == "zulauf" else "NF-Permeat",
            key="bw_nf_energie_basis",
            disabled=not aktiv["nf"],
        )

    with st.expander("FCDI – kapazitive Deionisation", expanded=aktiv["fcdi"]):
        y_fcdi = st.slider(
            "FCDI-Ausbeute (%)",
            min_value=1.0,
            max_value=99.0,
            value=_clamp(p_default["y_fcdi"], 1.0, 99.0),
            step=1.0,
            key="bw_y_fcdi",
            disabled=not aktiv["fcdi"],
        )

    with st.expander("Energie, Bilanzierung und Modell", expanded=False):
        eta_default_pct = int(
            round(_clamp(float(p_default["eta_pumpe"]) * 100.0, 60.0, 80.0))
        )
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


# ============================================================
# 7. VARIANTENVERGLEICH & WARNUNGEN
# ============================================================

vergleich = sichere_vergleich(p_basis)
if not isinstance(vergleich, dict):
    vergleich = normalisiere_vergleich(vergleich)

vergleich_df = vergleiche_als_dataframe(vergleich)

for var_name, eintrag in vergleich.items():
    if not isinstance(eintrag, dict):
        continue
    var_warnungen = eintrag.get("warnungen") or []
    if "fehler" in eintrag:
        st.error(f"**{var_name}:** {eintrag['fehler']}")
    elif var_warnungen:
        st.warning(f"**{var_name}:** " + " | ".join(str(w) for w in var_warnungen))



# ============================================================
# 8. ERGEBNISSE, BILANZ UND VARIANTENVERGLEICH
# ============================================================

warnungen = []

if isinstance(res.get("warnungen"), list):
    warnungen.extend(str(w) for w in res["warnungen"])

for var_name, eintrag in vergleich.items():
    if isinstance(eintrag, dict) and isinstance(eintrag.get("warnungen"), list):
        for w in eintrag["warnungen"]:
            warnungen.append(f"{var_name}: {w}")

if warnungen:
    with st.expander(
        f"Hinweise und Modellwarnungen ({len(warnungen)})",
        expanded=False
    ):
        for w in warnungen:
            st.write(f"- {w}")


# ------------------------------------------------------------
# Kennzahlen
# ------------------------------------------------------------

# ------------------------------------------------------------
# Kennzahlen – vier Werte in der oberen Leiste
# ------------------------------------------------------------

spez_kosten_eur = hole_spez_kosten_eur_m3(kenn, strompreis)
spez_kosten_ct = _safe_float(
    kenn.get("energiekosten_ct_m3"),
    default=np.nan
)

e_spez_gesamt = _safe_float(
    kenn.get("e_spez", {}).get("gesamt"),
    default=np.nan
)

c1, c2, c3, c4 = st.columns(4)

metric_safe(
    c1,
    "Ausbeute gesamt",
    fmt_de(kenn.get("ausbeute"), 1),
    "%"
)

metric_safe(
    c2,
    "Produkt-TDS",
    fmt_de(kenn.get("tds_produkt"), 1),
    "mg/L"
)

metric_safe(
    c3,
    "Spez. Energie",
    fmt_de(e_spez_gesamt, 3),
    "kWh/m³"
)

metric_safe(
    c4,
    "Stromkosten",
    fmt_de(spez_kosten_ct, 2),
    "ct/m³"
)

st.caption(
    f"Spezifische Energiekosten: "
    f"{fmt_de(spez_kosten_eur, 3)} €/m³ Produktwasser "
    f"bei {fmt_de(strompreis, 2)} €/kWh Strompreis."
)

# ------------------------------------------------------------
# Tabs
# ------------------------------------------------------------

tab_bilanz, tab_vergleich = st.tabs(
    ["Bilanz & Stoffströme", "Variantenvergleich"]
)


# ============================================================
# TAB 1: BILANZ UND STOFFSTRÖME
# ============================================================

with tab_bilanz:

    if not df.empty:

        df_anzeige = format_dataframe(
            df,
            [
                "Volumenstrom (m³/h)",
                "TDS (mg/L)",
                "Sulfat (mg/L)",
                "TDS-Fracht (g/h)"
            ],
            stellen=2,
        )

        st.dataframe(
            df_anzeige,
            width="stretch",
            hide_index=True
        )

        st.download_button(
            label="Bilanz als CSV herunterladen",
            data=csv_export(df),
            file_name="bilanz_brackwasser.csv",
            mime="text/csv",
        )

        vol_fig = baue_volumenstrom_chart(df)
        konz_fig = baue_konzentrations_chart(df)

        if vol_fig is not None or konz_fig is not None:

            col_vol, col_konz = st.columns(2)

            if vol_fig is not None:
                col_vol.plotly_chart(
                    vol_fig,
                    width="stretch"
                )

            if konz_fig is not None:
                col_konz.plotly_chart(
                    konz_fig,
                    width="stretch"
                )

    else:
        st.info("Keine Bilanzdaten verfügbar.")


# ============================================================
# TAB 2: VARIANTENVERGLEICH
# ============================================================

with tab_vergleich:

    if not vergleich_df.empty:

        st.subheader(
            "Technologien und Gesamtergebnisse je Variante"
        )

        details = stufenvergleich(
            vergleich,
            vergleich_df
        )

        zahlen = [
            c for c in details.columns
            if c not in ("Variante", "Stufe", "Status")
        ]

        ansicht = format_dataframe(
            details,
            zahlen,
            stellen=2
        )

        gesamtzeilen = ansicht.index[
            ansicht["Stufe"] == "Gesamt"
        ]

        vergleich_anzeige = ansicht.style.set_properties(
            subset=pd.IndexSlice[gesamtzeilen, :],
            **{
                "background-color": "#E4F4F2",
                "color": "#124E52",
                "font-weight": "bold"
            },
        )

        st.dataframe(
            vergleich_anzeige,
            width="stretch",
            hide_index=True,
            height=38 + 35 * len(ansicht),
        )

        st.caption(
            "Rückhalt je Stufe bezogen auf den jeweiligen Zulauf, "
            "gesamt auf das Rohwasser. "
            "SEC und Stromkosten je m³ Permeat oder Diluat, "
            "gesamt je m³ fertiges Produktwasser. "
            "Das NF-Permeat umfasst Rückführung und Produktanteil. "
            "Bei 0 mg/L im Zulauf ist der jeweilige Rückhalt "
            "nicht definiert (–)."
        )

        # ----------------------------------------------------
        # Diagramm: Ausbeute und Stromkosten
        # ----------------------------------------------------

        var_fig = baue_varianten_chart(vergleich_df)

        if var_fig is not None:
            st.plotly_chart(
                var_fig,
                width="stretch"
            )

    else:
        st.info("Kein Variantenvergleich verfügbar.")


