#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Created on Tue Sep 22 10:35:53 2026

@author: rafaelszeliga
"""
# arquivo dashboard_ruas_dez_26.py
# para rodar no streamlit
#### para rodar no terminal:
#### streamlit run dashboard_ruas_dez_26.py

# pip install pydeck

import streamlit as st
import pandas as pd
import geopandas as gpd
import pydeck as pdk
import matplotlib.pyplot as plt
import numpy as np
import streamlit.components.v1 as components

# Configuração da página para ocupar a tela toda
def dashboard_ruas_RF():
    st.title("NDS Speed Viewer - Streets")
    
    # Função auxiliar: converte '#RRGGBB' para [R, G, B, alpha]
    def hex_to_rgba(hex_str, alpha=255):
        hex_str = hex_str.lstrip("#")
        return [int(hex_str[i:i+2], 16) for i in (0, 2, 4)] + [alpha]
    
    # 1. Carregamento dos Dados
    @st.cache_data(ttl=600)
    def carregar_camada(caminho_gpkg):
        gdf = gpd.read_file(caminho_gpkg)
        # PyDeck exige coordenadas geográficas WGS84 (EPSG:4326)
        if gdf.crs is None or gdf.crs.to_epsg() != 4326:
            gdf = gdf.to_crs(epsg=4326)
        return gdf
    
    # Caminhos dos arquivos
    
    caminho_ruas = "https://github.com/raszeliga/nds-85-v3/raw/refs/heads/main/steets/malha_viaria_curitiba_3_full.gpkg"
    
    caminho_limite = "https://github.com/raszeliga/nds-85/raw/refs/heads/main/gpkg/bairros_dissolvido.gpkg"
    caminho_bairros = "https://github.com/raszeliga/nds-85/raw/refs/heads/main/gpkg/divisa_bairros_2.gpkg"
    
    # Caminhos dos corredores de transporte
    caminho_biarticulado = "https://github.com/raszeliga/nds-85/raw/refs/heads/main/gpkg/eixos_biarticulados_dissolv_v3a.gpkg"
    caminho_linha_verde = "https://github.com/raszeliga/nds-85/raw/refs/heads/main/gpkg/Linha_Verde_Dissolv_2.gpkg"
    caminho_contorno = "https://github.com/raszeliga/nds-85/raw/refs/heads/main/gpkg/Contorno_dissolv.gpkg"
    caminho_br277 = "https://github.com/raszeliga/nds-85/raw/refs/heads/main/gpkg/BR-277.gpkg"
    caminho_comend = "https://github.com/raszeliga/nds-85/raw/refs/heads/main/gpkg/comend_franco.gpkg"
    
    try:
        gdf_ruas = carregar_camada(caminho_ruas)
        gdf_limite = carregar_camada(caminho_limite)
        gdf_bairros = carregar_camada(caminho_bairros)
        gdf_biarticulado = carregar_camada(caminho_biarticulado)
        gdf_linha_verde = carregar_camada(caminho_linha_verde)
        gdf_contorno = carregar_camada(caminho_contorno)
        gdf_277 = carregar_camada(caminho_br277)
        gdf_comend = carregar_camada(caminho_comend)
    except Exception as e:
        st.error(f"Erro ao carregar os arquivos GPKG: {e}")
        st.stop()
    
    # --- 2. SIDEBAR: SELETORES E CAMADAS ---
    opcoes_velocidade = ["Observed Speeds - 85th", "Observed Speeds - Mean Speed", "Random Forest Model"]
    colunas_disponiveis = [col for col in opcoes_velocidade if col in gdf_ruas.columns]
    
    if not colunas_disponiveis:
        st.error(f"As colunas {opcoes_velocidade} não foram encontradas no GPKG. Colunas disponíveis: {list(gdf_ruas.columns)}")
        st.stop()
    
    st.sidebar.header("Variable Selection")
    coluna_selecionada = st.sidebar.selectbox("Speed Variable:", colunas_disponiveis, index=0)
    ###
    
    st.sidebar.markdown("---")
    st.sidebar.header("Styling")
    opacidade_pct = st.sidebar.slider("Street Opacity (%)", min_value=0, max_value=100, value=100, step=5)
    espessura_linha = st.sidebar.slider("Line Width (px)", min_value=0.5, max_value=5.0, value=4.0, step=0.5)
    # inclinacao_45 = st.sidebar.checkbox("3D Tilt (45°)", value=False)
    
    
    st.sidebar.markdown("---")
    st.sidebar.header("Transportation Corridors")
    mostrar_biarticulado = st.sidebar.checkbox(r"$\textcolor{#0a0a0a}{\text{━━━}}$ Structuring Axes", value=False)
    mostrar_linha_verde = st.sidebar.checkbox(r"$\textcolor{#009E60}{\text{━━━}}$ Linha Verde", value=False)
    mostrar_contorno = st.sidebar.checkbox(r"$\textcolor{#6ac781}{\text{━━━}}$ Ringroad", value=False)
    mostrar_277 = st.sidebar.checkbox(r"$\textcolor{#5E17EB}{\text{━━━}}$ Roadway BR-277", value=False)
    mostrar_comend = st.sidebar.checkbox(r"$\textcolor{#dcdcdc}{\text{━━━}}$ Av das Torres", value=False)
    
    st.sidebar.markdown("---")
    st.sidebar.header("Administrative Divisions")
    mostrar_bairros = st.sidebar.checkbox("Neighborhoods Boundaries", value=False)
    
    # --- 3. CONFIGURAÇÕES DE CORES E CÂMERA ---
    alpha_val = int(255 * (opacidade_pct / 100.0))
    N_CLASSES = 5
    colormap = plt.colormaps["YlOrRd"] # YlOrRd Reds Spectral_r
    cores_rgba = [colormap((i + 0.5) / N_CLASSES) for i in range(N_CLASSES)]
    cores_linhas_rgba = [[int(r * 255), int(g * 255), int(b * 255), alpha_val] for r, g, b, _ in cores_rgba]
    
    def calc_cor_faixas(val):
        if pd.isna(val):
            return [180, 180, 180, 80]
        if val <= 20:
            return cores_linhas_rgba[0] # 0 - 20
        elif val <= 30:
            return cores_linhas_rgba[1] # 20 - 30
        elif val <= 40:
            return cores_linhas_rgba[2] # 30 - 40
        elif val <= 50:
            return cores_linhas_rgba[3] # 40 - 50
        else:
            return cores_linhas_rgba[4] # 50+
    
    bounds = gdf_limite.total_bounds
    centro_lat = (bounds[1] + bounds[3]) / 2
    centro_lon = (bounds[0] + bounds[2]) / 2
    
    # pitch_atual = 45.0 if inclinacao_45 else 0.0
    
    view_state = pdk.ViewState(
        latitude=centro_lat,
        longitude=centro_lon,
        zoom=11,
        pitch = 0 # pitch = pitch_atual para habilitar o botão seletor 
    )
    
    
    url_esri_gray = "https://services.arcgisonline.com/ArcGIS/rest/services/Canvas/World_Light_Gray_Base/MapServer/tile/{z}/{y}/{x}"
    
    # --- 4. CONSTRUÇÃO DO MAPA ---
    df_temp = gdf_ruas.copy()
    df_temp["line_color"] = df_temp[coluna_selecionada].apply(calc_cor_faixas)
    df_temp["valor_formatado"] = df_temp[coluna_selecionada].apply(
        lambda x: f"{x:.2f}" if pd.notnull(x) else "N/A"
    )
    
    camadas = [
        pdk.Layer(
            "TileLayer",
            id="esri-base",
            data=url_esri_gray,
            min_zoom=0,
            max_zoom=16,
            tile_size=256,
            pickable=False
        ),
        # Camada principal: LINHAS da malha viária
        pdk.Layer(
            "GeoJsonLayer",
            df_temp.__geo_interface__,
            id="layer-ruas",
            stroked=True,
            filled=False,
            get_line_color="properties.line_color",
            line_width_min_pixels=espessura_linha,
            pickable=True,
            auto_highlight=True,
            highlight_color=[0, 255, 255, 255]
        ),
        pdk.Layer(
            "GeoJsonLayer",
            gdf_limite.__geo_interface__,
            id="layer-limite",
            stroked=True,
            filled=False,
            get_line_color=[30, 30, 30, 255],
            line_width_min_pixels=1.2,
            pickable=False
        )
    ]
    
    # Camadas opcionais (ligar/desligar pela sidebar)
    if mostrar_biarticulado:
        camadas.append(pdk.Layer("GeoJsonLayer",
                                 gdf_biarticulado.__geo_interface__,
                                 id="biart",
                                 stroked=True,
                                 filled=False,
                                 get_line_color=hex_to_rgba("#0a0a0a"),
                                 line_width_min_pixels=2.5))
    if mostrar_linha_verde:
        camadas.append(pdk.Layer("GeoJsonLayer",
                                 gdf_linha_verde.__geo_interface__,
                                 id="lv", stroked=True,
                                 filled=False,
                                 get_line_color=hex_to_rgba("#009E60"),
                                 line_width_min_pixels=2.5))
    if mostrar_contorno:
        camadas.append(pdk.Layer("GeoJsonLayer",
                                 gdf_contorno.__geo_interface__,
                                 id="cont",
                                 stroked=True,
                                 filled=False,
                                 get_line_color=hex_to_rgba("#6ac781"),
                                 line_width_min_pixels=2.0))
    if mostrar_277:
        camadas.append(pdk.Layer("GeoJsonLayer",
                                 gdf_277.__geo_interface__,
                                 id="br277",
                                 stroked=True,
                                 filled=False,
                                 get_line_color=hex_to_rgba("#5E17EB"),
                                 line_width_min_pixels=2.0))
    if mostrar_comend:
        camadas.append(pdk.Layer("GeoJsonLayer",
                                 gdf_comend.__geo_interface__,
                                 id="comend",
                                 stroked=True,
                                 filled=False,
                                 get_line_color=hex_to_rgba("#dcdcdc"),
                                 line_width_min_pixels=2.0))
    if mostrar_bairros:
        camadas.append(pdk.Layer("GeoJsonLayer",
                                 gdf_bairros.__geo_interface__,
                                 id="bairros",
                                 stroked=True,
                                 filled=False,
                                 get_line_color=[90, 90, 90, 180],
                                 line_width_min_pixels=1.0))
    
    tooltip = {
        "html": f"<b>{coluna_selecionada}:</b> {{valor_formatado}} km/h",
        "style": {
            "backgroundColor": "rgba(20, 20, 20, 0.85)",
            "color": "#ffffff",
            "fontFamily": "sans-serif",
            "fontSize": "12px",
            "padding": "6px 10px",
            "borderRadius": "4px"
        }
    }
    
    deck = pdk.Deck(layers=camadas, initial_view_state=view_state, map_style=None, tooltip=tooltip)
    
    # Renderização na tela principal
    st.pydeck_chart(deck, use_container_width=True, height=650)
    
    # --- 5. LEGENDA ---
    faixas_intervalos = ["≤ 20", "20 – 30", "30 – 40", "40 – 50", "> 50"]
    cores_rgb_str = [f"rgb({int(r*255)}, {int(g*255)}, {int(b*255)})" for r, g, b, _ in cores_rgba]
    
    itens_legenda = "".join([
        f"""
        <div style="flex: 1; display: flex; flex-direction: column; align-items: center; gap: 5px;">
            <div style="width: 100%; height: 14px; background-color: {cor}; border-radius: 3px; border: 1px solid rgba(0, 0, 0, 0.35);"></div>
            <span style="font-size: 11px; color: #222; font-family: sans-serif;">{intervalo}</span>
        </div>
        """ for cor, intervalo in zip(cores_rgb_str, faixas_intervalos)
    ])
    
    legenda_html = f"""
    <div style="font-family: sans-serif; padding: 10px 14px; background: #fbfbfb; border-radius: 8px; border: 1px solid #d0d0d0;">
        <div style="display: flex; justify-content: space-between; margin-bottom: 8px;">
            <span style="font-size: 12px; font-weight: 700; color: #1c1c1e;">Scale (km/h): {coluna_selecionada}</span>
            <span style="font-size: 11px; color: #666;">Fixed (5 Classes)</span>
        </div>
        <div style="display: flex; gap: 8px;">{itens_legenda}</div>
    </div>
    """
    components.html(legenda_html, height=85)
    
    # Imagem única com todas as logos alinhadas à esquerda
    st.write("")  # Espaçamento vertical discreto
    st.image("https://github.com/raszeliga/nds-85/blob/main/logos/logos-juntas-2.jpg?raw=true", width=650)

