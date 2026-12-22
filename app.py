#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Created on Wed Sep 30 16:11:38 2026

@author: rafaelszeliga
"""

# para rodar no streamlit
#### para rodar no terminal:
#### streamlit run app.py

# pip install pydeck

from dashboard_fatores import render_fatores
from dashboard_observed_sincronizados import render_observed_sincronizados
from dashboard_observed_hours import render_observed_hours
from dashboard_modelos_sincronizados import render_modelos_sincronizados
from dashboard_ruas import render_ruas_rf
import streamlit as st

st.set_page_config(layout="wide", page_title="Urban Spatial Analysis")

# Seletor no topo da sidebar
menu_modulo = st.sidebar.selectbox(
    "Select the Analysis Module:",
    ["Observed Speeds (Hours)",
     "Observed Speeds (Comparison)",
     "Contributing Factors",
     "Predictive Models (Comparison)",
     "Predictive Model - Streets (Random Forest)"
     ],
)

st.sidebar.markdown("---")

if menu_modulo == "Observed Speeds (Hours)":
  render_observed_hours()
elif menu_modulo == "Observed Speeds (Comparison)":
  render_observed_sincronizados()
elif menu_modulo == "Contributing Factors":
  render_fatores()
elif menu_modulo == "Predictive Models (Comparison)":
  render_modelos_sincronizados()
elif menu_modulo == "Predictive Model - Streets (Random Forest)":
  render_ruas_rf()
