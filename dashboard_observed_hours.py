#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Created on Tue Sep 22 10:35:53 2026

@author: rafaelszeliga
"""

# para rodar no streamlit
#### para rodar no terminal:
#### streamlit run dashboard_modelos.py

# pip install pydeck

import streamlit as st
import pandas as pd
import geopandas as gpd
import pydeck as pdk
import matplotlib.pyplot as plt
import matplotlib.colors as mcolors
import numpy as np
import plotly.graph_objects as go
from plotly.subplots import make_subplots
import streamlit.components.v1 as components
import io
import requests

# Funções auxiliares e de cache no escopo global do módulo
# Função auxiliar: converte '#RRGGBB' para [R, G, B, 255]
def hex_to_rgba(hex_str, alpha=255):
    hex_str = hex_str.lstrip("#")
    return [int(hex_str[i:i+2], 16) for i in (0, 2, 4)] + [alpha]

# Carregamento dos Dados
@st.cache_data(ttl=300)
def carregar_camada_remota(url: str) -> gpd.GeoDataFrame:
    # Cabeçalho que instrui os proxies e a CDN a buscarem o arquivo original
    headers = {"Cache-Control": "no-cache", "Pragma": "no-cache"}
    response = requests.get(url, headers=headers)
    response.raise_for_status()
    
    # BytesIO evita que o GDAL precise interpretar a URL diretamente
    gdf = gpd.read_file(io.BytesIO(response.content))
    if gdf.crs is None or gdf.crs.to_epsg() != 4326:
        gdf = gdf.to_crs(epsg=4326)
    return gdf

def carregar_camada(caminho_gpkg):
    gdf = gpd.read_file(caminho_gpkg)
    # PyDeck e Leaflet exigem coordenadas geográficas WGS84 (EPSG:4326)
    if gdf.crs is None or gdf.crs.to_epsg() != 4326:
        gdf = gdf.to_crs(epsg=4326)
    return gdf

def render_observed_hours():
    st.title("NDS Speed Viewer")
    st.subheader("Interactive Hourly Speed Analysis")
    st.caption("V85 represents the 85th percentile speed (only considered speeds that exceed 5 km/h).")

    # Caminhos dos arquivos
    caminho_hex = "https://github.com/raszeliga/nds-85/raw/refs/heads/main/gpkg/grade_h9_nds_horarios_v3.gpkg"
    caminho_limite = "https://github.com/raszeliga/nds-85/raw/refs/heads/main/gpkg/bairros_dissolvido.gpkg"
    
    # bairos de Curitiba
    caminho_bairros = "https://github.com/raszeliga/nds-85/raw/refs/heads/main/gpkg/divisa_bairros_2.gpkg"
    
    # Caminhos dos corredores de transporte
    caminho_biarticulado = "https://github.com/raszeliga/nds-85/raw/refs/heads/main/gpkg/eixos_biarticulados_dissolv_v3a.gpkg"
    caminho_linha_verde = "https://github.com/raszeliga/nds-85/raw/refs/heads/main/gpkg/Linha_Verde_Dissolv_2.gpkg"
    caminho_contorno = "https://github.com/raszeliga/nds-85/raw/refs/heads/main/gpkg/Contorno_dissolv.gpkg"
    caminho_br277 = "https://github.com/raszeliga/nds-85/raw/refs/heads/main/gpkg/BR-277.gpkg"
    caminho_comend = "https://github.com/raszeliga/nds-85/raw/refs/heads/main/gpkg/comend_franco.gpkg"
    
    
    try:
        gdf_hex = carregar_camada(caminho_hex)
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
    
        
    # Identificação colunas de horário
    colunas_disponiveis = [
        col
        for col in gdf_hex.select_dtypes(include=[np.number]).columns
        if col.lower() not in ["index", "id", "fid", "geometry"]
    ]

    if not colunas_disponiveis:
        st.error("Nenhuma coluna de velocidade encontrada no arquivo GPKG")
        st.stop()
    
    # --- 2. SIDEBAR: SELETORES E CAMADAS ---
    st.sidebar.header("Layer Styling")
    opacidade_pct = st.sidebar.slider(
    "Hexagon Opacity (%)", 
    min_value=0, 
    max_value=100, 
    value=65,  # mantém o padrão original de 65%
    step=5
    )

    st.sidebar.markdown("---")
    st.sidebar.header("Transportation Corridors")
    mostrar_biarticulado = st.sidebar.checkbox(r"$\textcolor{#D00000}{\text{━━━}}$ Structuring Axes", value=False)
    mostrar_linha_verde = st.sidebar.checkbox(r"$\textcolor{#009E60}{\text{━━━}}$ Linha Verde Road", value=False)
    mostrar_contorno = st.sidebar.checkbox(r"$\textcolor{#e9ed13}{\text{━━━}}$ Ringroad", value=False)
    mostrar_277 = st.sidebar.checkbox(r"$\textcolor{#5E17EB}{\text{━━━}}$ BR-277 Roadway", value=False)
    mostrar_comend = st.sidebar.checkbox(r"$\textcolor{#1C1C1E}{\text{━━━}}$ Comendador Franco Avenue", value=False)

    st.sidebar.markdown("---")
    st.sidebar.header("Administrative Divisions")
    mostrar_bairros = st.sidebar.checkbox("Neighborhoods Boundaries", value=False)
    
    # 3. Configurações Compartilhadas de Cores e Câmera
    alpha_hex = int(255 * (opacidade_pct / 100.0)) # grau de transparência
    N_CLASSES = 5
    colormap = plt.colormaps["YlOrRd"]
    cores_rgba = [colormap((i + 0.5) / N_CLASSES) for i in range(N_CLASSES)]
    cores_hex_rgba = [[int(r * 255), int(g * 255), int(b * 255), alpha_hex] for r, g, b, _ in cores_rgba]
    
    def calc_cor_faixas(val):
        if pd.isna(val):
            return [180, 180, 180, 80]
        if val <= 20:
            return cores_hex_rgba[0] # 0 - 20
        elif val <= 30:
            return cores_hex_rgba[1] # 20 - 30
        elif val <= 40:
            return cores_hex_rgba[2] # 30 - 40
        elif val <= 50:
            return cores_hex_rgba[3] # 40 - 50
        else:
            return cores_hex_rgba[4] # 50+
    
    # Ajuste da Câmera (baseado na extensão do limite municipal)
    bounds = gdf_limite.total_bounds
    centro_lat = (bounds[1] + bounds[3]) / 2
    centro_lon = (bounds[0] + bounds[2]) / 2
    
    view_state = pdk.ViewState(
        latitude=centro_lat,
        longitude=centro_lon,
        zoom=10,
        pitch=0
    )
    
    # Camada BASE: ESRI Gray (Light) Canvas
    # Nota: O ArcGIS utiliza a rota /tile/{z}/{y}/{x}
    url_esri_gray = "https://services.arcgisonline.com/ArcGIS/rest/services/Canvas/World_Light_Gray_Base/MapServer/tile/{z}/{y}/{x}"
    
    # 4. Funções geradoras de elementos
    def gerar_deck_e_legenda(coluna_nome, sufixo_id="main"):
        # Atualização direta de atributos sem re-serializar toda a geometria
        gdf_hex["fill_color"] = [calc_cor_faixas(v) for v in gdf_hex[coluna_nome]]
        gdf_hex["valor_formatado"] = gdf_hex[coluna_nome].apply(
            lambda x: f"{x:.2f}" if pd.notnull(x) else "N/A"
        )

        camadas = [
            pdk.Layer(
                "TileLayer",
                id=f"esri-base-{sufixo_id}",
                data=url_esri_gray,
                min_zoom=0,
                max_zoom=16,
                tile_size=256,
                pickable=False,
            ),
            pdk.Layer(
                "GeoJsonLayer",
                gdf_hex,
                id=f"layer-hex-{sufixo_id}",
                stroked=True,
                filled=True,
                get_fill_color="fill_color",
                get_line_color=[180, 180, 180, 80],
                line_width_min_pixels=0.5,
                pickable=True,
                auto_highlight=True,
                highlight_color=[255, 255, 0, 200],
            ),
            pdk.Layer(
                "GeoJsonLayer",
                gdf_limite,
                id=f"layer-limite-{sufixo_id}",
                stroked=True,
                filled=False,
                get_line_color=[30, 30, 30, 255],
                line_width_min_pixels=1.2,
                pickable=False,
            ),
        ]
    
    # Adição das redes lineares (sempre sobrepostas a todas as camadas anteriores)
        if mostrar_biarticulado:
            camadas.append(pdk.Layer("GeoJsonLayer", gdf_biarticulado.__geo_interface__, id=f"biart-{sufixo_id}", stroked=True, filled=False, get_line_color=hex_to_rgba("#D00000"), line_width_min_pixels=2.5))
        if mostrar_linha_verde:
            camadas.append(pdk.Layer("GeoJsonLayer", gdf_linha_verde.__geo_interface__, id=f"lv-{sufixo_id}", stroked=True, filled=False, get_line_color=hex_to_rgba("#009E60"), line_width_min_pixels=2.5))
        if mostrar_contorno:
            camadas.append(pdk.Layer("GeoJsonLayer", gdf_contorno.__geo_interface__, id=f"cont-{sufixo_id}", stroked=True, filled=False, get_line_color=hex_to_rgba("#e9ed13"), line_width_min_pixels=3.5))
        if mostrar_277:
            camadas.append(pdk.Layer("GeoJsonLayer", gdf_277.__geo_interface__, id=f"br277-{sufixo_id}", stroked=True, filled=False, get_line_color=hex_to_rgba("#5E17EB"), line_width_min_pixels=2.0))
        if mostrar_comend:
            camadas.append(pdk.Layer("GeoJsonLayer", gdf_comend.__geo_interface__, id=f"comend-{sufixo_id}", stroked=True, filled=False, get_line_color=hex_to_rgba("#1C1C1E"), line_width_min_pixels=2.0))
        if mostrar_bairros:
            camadas.append(pdk.Layer("GeoJsonLayer", gdf_bairros.__geo_interface__, id=f"bairros-{sufixo_id}", stroked=True, filled=False, get_line_color=[90, 90, 90, 180], line_width_min_pixels=1.0))

        tooltip = {
            "html": f"<b>{coluna_nome}:</b> {{valor_formatado}} km/h",
            "style": {
                "backgroundColor": "rgba(20, 20, 20, 0.85)",
                "color": "#ffffff",
                "fontFamily": "sans-serif",
                "fontSize": "11px",
                "padding": "6px 10px",
                "borderRadius": "4px",
                "zIndex": "1000"
            }
        }
        
        deck = pdk.Deck(layers=camadas, initial_view_state=view_state, map_style=None, tooltip=tooltip)

        # Definição dos intervalos/faixas de acordo com a função calc_cor_faixas
        faixas_intervalos = [
            "≤ 20",
            "20 – 30",
            "30 – 40",
            "40 – 50",
            "> 50"
        ]

        cores_rgb_str = [f"rgb({int(r*255)}, {int(g*255)}, {int(b*255)})" for r, g, b, _ in cores_rgba]

        # Constrói cada bloco individual (retângulo colorido + rótulo min - max embaixo)
        itens_legenda = []
        for cor, intervalo in zip(cores_rgb_str, faixas_intervalos):
            item = f"""
            <div style="flex: 1; display: flex; flex-direction: column; align-items: center; gap: 5px;">
                <div style="
                    width: 100%; 
                    height: 18px; 
                    background-color: {cor}; 
                    border-radius: 4px; 
                    border: 1px solid rgba(0, 0, 0, 0.45);
                    box-sizing: border-box;
                "></div>
                <span style="font-size: 11px; color: #222; font-family: sans-serif; white-space: nowrap;">
                    {intervalo}
                </span>
            </div>
            """
            itens_legenda.append(item)

        blocos_html = "".join(itens_legenda)

        # Container idêntico ao modelo: cabeçalho com título à esquerda e subtítulo à direita
        legenda_html = f"""
        <div style="
            font-family: -apple-system, BlinkMacSystemFont, 'Segoe UI', Roboto, sans-serif;
            padding: 10px 14px;
            background: #fbfbfb;
            border-radius: 8px;
            border: 1px solid #d0d0d0;
            box-shadow: 0 1px 2px rgba(0,0,0,0.05);
        ">
            <div style="display: flex; justify-content: space-between; align-items: center; margin-bottom: 8px;">
                <span style="font-size: 12px; font-weight: 700; color: #1c1c1e;">
                    Speed-related risk (km/h): {coluna_nome}
                </span>
                <span style="font-size: 11px; color: #666;">
                    Fixed (5 Classes)
                </span>
            </div>
            <div style="display: flex; gap: 8px; width: 100%;">
                {blocos_html}
            </div>
        </div>
        """
        return deck, legenda_html
        
    def gerar_grafico_distribuicao(serie_limpa, coluna_nome):
        fig = make_subplots(
            rows=2,
            cols=1,
            shared_xaxes=True,
            row_heights=[0.25, 0.75],
            vertical_spacing=0.03
        )

        # 1. Boxplot
        fig.add_trace(
            go.Box(
                x=serie_limpa,
                name="",
                orientation="h",
                fillcolor="rgba(253, 174, 107, 0.65)",
                line=dict(color="#1a1a1a", width=1.0),
                boxpoints="outliers",
                jitter=0.15,
                marker=dict(color="#1a1a1a", size=3.5, opacity=0.75),
                showlegend=False
            ),
            row=1, col=1
        )
        
        # 2. Histograma
        fig.add_trace(
            go.Histogram(
                x=serie_limpa,
                name="Frequency",
                marker_color="#fdae6b",
                opacity=0.85,
                marker_line=dict(color="#333333", width=0.6),
                xbins=dict(
                    start=np.floor(serie_limpa.min()),
                    end=np.ceil(serie_limpa.max()),
                    size=2.0
                ),
                showlegend=False
            ),
            row=2, col=1
        )

        media_val = serie_limpa.mean()
        mediana_val = serie_limpa.median()
        
        fig.add_vline(
            x=media_val,
            line_width=1.5,
            line_dash="dash",
            line_color="#2b83ba",
            annotation_text=f"Mean: {media_val:.1f}",
            annotation_position="top left",
            row=2, col=1
        )
        fig.add_vline(
            x=mediana_val,
            line_width=1.5,
            line_dash="dot",
            line_color="#008837",
            annotation_text=f"Median: {mediana_val:.1f}",
            annotation_position="top right",
            row=2, col=1
        )

        fig.update_layout(
            height=380,
            margin=dict(l=20, r=20, t=15, b=20),
            plot_bgcolor="rgba(0,0,0,0)",
            paper_bgcolor="rgba(0,0,0,0)",
            bargap=0.05
        )
        
        fig.update_yaxes(showticklabels=False, row=1, col=1)
        fig.update_yaxes(title_text="Frequency", gridcolor="rgba(200, 200, 200, 0.25)", row=2, col=1)
        fig.update_xaxes(title_text=coluna_nome, dtick=10, gridcolor="rgba(200, 200, 200, 0.25)", row=2, col=1)
        
        return fig
    
    # Estilização CSS para cartões de métricas
    st.markdown(
        """
        <style>
        [data-testid="stMetricValue"] {
            font-size: 1.25rem !important;
            line-height: 1.2 !important;
        }
        [data-testid="stMetricLabel"] {
            font-size: 0.8rem !important;
        }
        </style>
    """,
        unsafe_allow_html=True,
    )
    
    # 5. Layout Dividido: 60% Mapa à Esquerda e 40% Gráficos/Estatísticas à Direita
    col_mapa, col_stats = st.columns([0.6, 0.4], gap="large")

    with col_mapa:
        # 1. Garante que a chave do slider exista no session_state com a primeira hora
        if "slider_hora_top" not in st.session_state:
            st.session_state.slider_hora_top = colunas_disponiveis[0]

        # Descobre o índice atual a partir do valor real do slider
        idx_atual = colunas_disponiveis.index(st.session_state.slider_hora_top)

        # 2. Callbacks que atualizam DIRETAMENTE a chave do slider
        def retroceder_hora():
            idx = colunas_disponiveis.index(st.session_state.slider_hora_top)
            if idx > 0:
                st.session_state.slider_hora_top = colunas_disponiveis[idx - 1]

        def avancar_hora():
            idx = colunas_disponiveis.index(st.session_state.slider_hora_top)
            if idx < len(colunas_disponiveis) - 1:
                st.session_state.slider_hora_top = colunas_disponiveis[idx + 1]

        # 3. Layout dos botões e do slider
        btn_col_prev, slider_col, btn_col_next = st.columns([1, 8, 1], vertical_alignment="bottom")

        with btn_col_prev:
            st.button(
                "◀", 
                on_click=retroceder_hora, 
                disabled=(idx_atual == 0),
                width='stretch',
                help="Previous hour",
                key="btn_prev"
            )

        with slider_col:
            # O slider lê e grava diretamente em st.session_state.slider_hora_top
            coluna_selecionada = st.select_slider(
                label="Advance Hour:",
                options=colunas_disponiveis,
                key="slider_hora_top"
            )

        with btn_col_next:
            st.button(
                "▶", 
                on_click=avancar_hora, 
                disabled=(idx_atual == len(colunas_disponiveis) - 1),
                width='stretch',
                help="Next hour",
                key="btn_next"
            )

        # 4. Renderização do mapa e legenda
        deck, leg = gerar_deck_e_legenda(coluna_selecionada, sufixo_id="main")
        st.pydeck_chart(deck, width='stretch', height=580)
        components.html(leg, height=90)

    with col_stats:
        st.subheader(f"Analysis: {coluna_selecionada}")

        dados_coluna = gdf_hex[coluna_selecionada]
        serie_limpa = dados_coluna.dropna()
        
    # Gráfico Boxplot + Histograma
        fig = gerar_grafico_distribuicao(serie_limpa, coluna_selecionada)
        st.plotly_chart(fig, width='stretch')

        st.markdown("##### Descriptive Metrics")

        m1, m2, m3 = st.columns(3)
        m1.metric("Mean", f"{serie_limpa.mean():.2f}")
        m2.metric("Median", f"{serie_limpa.median():.2f}")
        m3.metric("Std Dev", f"{serie_limpa.std():.2f}")

        m4, m5, m6 = st.columns(3)
        m4.metric("Minimum", f"{serie_limpa.min():.2f}")
        m5.metric("Maximum", f"{serie_limpa.max():.2f}")
        with m6:
            with st.container(border=True):
                st.metric(
                    label="Total Count",
                    value=f"{dados_coluna.notna().sum():,}",
                    help="Total number of filled hexagons",
                )
    
    # Rodapé informativo
    st.markdown("---")
    with st.expander("About the Database and Machine Learning Models applied"):
        st.markdown("""
        - **V85:** represents the 85th percentile speed (only considered speeds that exceed 5 km/h).
        - **Spatial Resolution:** Hexagonal grid H3 Resolution 9 (the hexagons are approximately 200m on each side).
        - **Scope:** Municipality of Curitiba / Urban Limits.
        - **Linear Systems:** Main roads and public transport layers can be activated via the side menu to provide context for urban corridors.
        - **Data:** IPPUC / Municipal open data (2023–2026) and OpenStreetMap Data.
        - Speeds for the morning, afternoon, evening, and early morning periods refer to field collected data.
        """)

    # Imagem única com todas as logos alinhadas à esquerda
    st.write("")  # Espaçamento vertical discreto
    st.image("https://github.com/raszeliga/nds-85/blob/main/logos/logos-juntas-2.jpg?raw=true", width=650)

if __name__ == "__main__":
    render_observed_hours()
