import streamlit as st
import pandas as pd
import geopandas as gpd
import pydeck as pdk
import matplotlib.pyplot as plt
import numpy as np
import streamlit.components.v1 as components
from matplotlib.colors import BoundaryNorm, ListedColormap


def render_modelos_rf():
    st.title("Random Forest Model Viewer")

    # ==========================================================================
    # 0. CONFIGURAÇÃO FIXA DA VARIÁVEL E FAIXAS
    # ==========================================================================
    VARIAVEL_COLUNA = "V85 - Random Forest"
    VARIAVEL_LABEL = "Speed"
    VARIAVEL_UNIDADE = "km/h"
    VARIAVEL_CMAP = "YlOrRd"  # YlOrRd Reds Spectral_r

    LIMITES_CLASSES = [0.0, 20.0, 30.0, 40.0, 50.0, np.inf]
    ROTULOS_CLASSES = ["0 – 20", "20 – 30", "30 – 40", "40 – 50", "50 – Higher"]
    N_CLASSES = len(ROTULOS_CLASSES)

    OPACIDADE_BASE_PCT = 30
    ALPHA_BASE = int(round(255 * (OPACIDADE_BASE_PCT / 100.0)))  # ~77
    ALPHA_DESTAQUE = 255  # 100% para inferidos e medidos

    def hex_to_rgba(hex_str, alpha=255):
        hex_str = hex_str.lstrip("#")
        return [int(hex_str[i:i+2], 16) for i in (0, 2, 4)] + [alpha]

    # ==========================================================================
    # 1. CARREGAMENTO DOS DADOS
    # ==========================================================================
    @st.cache_data(ttl=600)
    def carregar_camada(caminho_gpkg):
        gdf = gpd.read_file(caminho_gpkg)
        if gdf.crs is None or gdf.crs.to_epsg() != 4326:
            gdf = gdf.to_crs(epsg=4326)
        return gdf

    caminho_modelos = "https://github.com/raszeliga/nds-85-v3/raw/refs/heads/main/gpkg/modelos_rf/gdf_dash_modelo_RF.gpkg"
    caminho_modelos_inferidos = "https://github.com/raszeliga/nds-85-v3/raw/refs/heads/main/gpkg/modelos_rf/gdf_dash_modelo_RF_inferido.gpkg"
    caminho_modelos_medidos = "https://github.com/raszeliga/nds-85-v3/raw/refs/heads/main/gpkg/modelos_rf/gdf_dash_modelo_RF_observado.gpkg"
    caminho_limite = "https://github.com/raszeliga/nds-85/raw/refs/heads/main/gpkg/bairros_dissolvido.gpkg"
    caminho_bairros = "https://github.com/raszeliga/nds-85/raw/refs/heads/main/gpkg/divisa_bairros_2.gpkg"

    caminho_biarticulado = "https://github.com/raszeliga/nds-85/raw/refs/heads/main/gpkg/eixos_biarticulados_dissolv_v3a.gpkg"
    caminho_linha_verde = "https://github.com/raszeliga/nds-85/raw/refs/heads/main/gpkg/Linha_Verde_Dissolv_2.gpkg"
    caminho_contorno = "https://github.com/raszeliga/nds-85/raw/refs/heads/main/gpkg/Contorno_dissolv.gpkg"
    caminho_br277 = "https://github.com/raszeliga/nds-85/raw/refs/heads/main/gpkg/BR-277.gpkg"
    caminho_comend = "https://github.com/raszeliga/nds-85/raw/refs/heads/main/gpkg/comend_franco.gpkg"

    try:
        gdf_modelos = carregar_camada(caminho_modelos)
        gdf_inferidos = carregar_camada(caminho_modelos_inferidos)
        gdf_medidos = carregar_camada(caminho_modelos_medidos)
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

    # ==========================================================================
    # 2. SIDEBAR - CONTROLES
    # ==========================================================================
    st.sidebar.header("Model Layers")
    mostrar_inferidos = st.sidebar.checkbox("Inferred", value=True)
    mostrar_medidos = st.sidebar.checkbox("Measured / Observed", value=True)
    
    st.sidebar.markdown("---")
    st.sidebar.header("Camera")
    inclinacao_45 = st.sidebar.checkbox("3D Tilt (45°)", value=False)

    st.sidebar.markdown("---")
    st.sidebar.header("Transportation Corridors")
    mostrar_biarticulado = st.sidebar.checkbox(r"$\textcolor{#0a0a0a}{\text{━━━}}$ Structuring Axes", value=False)
    mostrar_linha_verde = st.sidebar.checkbox(r"$\textcolor{#009E60}{\text{━━━}}$ Linha Verde Road", value=False)
    mostrar_contorno = st.sidebar.checkbox(r"$\textcolor{#e9ed13}{\text{━━━}}$ Ringroad", value=False)
    mostrar_277 = st.sidebar.checkbox(r"$\textcolor{#5E17EB}{\text{━━━}}$ BR-277 Roadway", value=False)
    mostrar_comend = st.sidebar.checkbox(r"$\textcolor{#dcdcdc}{\text{━━━}}$ Comendador Franco Avenue", value=False)

    st.sidebar.markdown("---")
    st.sidebar.header("Administrative Divisions")
    mostrar_bairros = st.sidebar.checkbox("Neighborhoods Boundaries", value=False)

    # ==========================================================================
    # 3. ESCALA (5 CLASSES FIXAS) E PREPARAÇÃO DAS CAMADAS
    # ==========================================================================
    cmap_base = plt.colormaps[VARIAVEL_CMAP]
    # Amostragem levemente afastada dos extremos para evitar saturação excessiva
    cores_rgb = cmap_base(np.linspace(0.08, 0.92, N_CLASSES))[:, :3]
    colormap = ListedColormap(cores_rgb)
    norm = BoundaryNorm(LIMITES_CLASSES, ncolors=N_CLASSES)

    def preparar_camada_velocidade(gdf, coluna, alpha):
        gdf_prep = gdf.copy()
        if coluna not in gdf_prep.columns:
            st.warning(f"Coluna '{coluna}' não encontrada em uma das camadas.")
            gdf_prep["fill_color"] = [[0, 0, 0, 0]] * len(gdf_prep)
            gdf_prep["valor_formatado"] = "N/A"
            gdf_prep["camada_origem"] = "N/A"
            return gdf_prep, pd.Series(dtype=float)

        serie = pd.to_numeric(gdf_prep[coluna], errors="coerce")

        def to_rgba(val):
            if pd.isna(val) or val < 0:
                return [0, 0, 0, 0]
            idx = int(np.clip(norm(val), 0, N_CLASSES - 1))
            r, g, b = cores_rgb[idx]
            return [int(r * 255), int(g * 255), int(b * 255), alpha]

        gdf_prep["fill_color"] = serie.apply(to_rgba)
        gdf_prep["valor_formatado"] = serie.apply(
            lambda x: f"{x:.2f}" if pd.notnull(x) else "N/A"
        )
        return gdf_prep, serie

    gdf_modelos_plot, serie_modelos = preparar_camada_velocidade(
        gdf_modelos, VARIAVEL_COLUNA, ALPHA_BASE
    )
    gdf_modelos_plot["camada_origem"] = "Model (Base - 30%)"

    gdf_inferidos_plot, _ = preparar_camada_velocidade(
        gdf_inferidos, VARIAVEL_COLUNA, ALPHA_DESTAQUE
    )
    gdf_inferidos_plot["camada_origem"] = "Inferred (100%)"

    gdf_medidos_plot, _ = preparar_camada_velocidade(
        gdf_medidos, VARIAVEL_COLUNA, ALPHA_DESTAQUE
    )
    gdf_medidos_plot["camada_origem"] = "Measured (100%)"

    # ==========================================================================
    # 4. CÂMERA CENTRALIZADA EM gdf_modelos
    # ==========================================================================
    bounds_fonte = gdf_modelos if not gdf_modelos.empty else gdf_limite
    minx, miny, maxx, maxy = bounds_fonte.total_bounds
    centro_lat = (miny + maxy) / 2
    centro_lon = (minx + maxx) / 2
    
    pitch_atual = 45.0 if inclinacao_45 else 0.0

    view_state = pdk.ViewState(
        latitude = centro_lat,
        longitude = centro_lon,
        zoom = 10.5,
        pitch = pitch_atual
    )

    # ==========================================================================
    # 5. CAMADAS PYDECK
    # ==========================================================================
    url_esri_gray = (
        "https://services.arcgisonline.com/ArcGIS/rest/services/Canvas/"
        "World_Light_Gray_Base/MapServer/tile/{z}/{y}/{x}"
    )

    camada_esri_base = pdk.Layer(
        "TileLayer",
        id="esri-gray-canvas",
        data=url_esri_gray,
        min_zoom=0,
        max_zoom=16,
        tile_size=256,
        pickable=False
    )
    # Base (30% preenchimento): contorno cinza claro
    camada_modelos = pdk.Layer(
        "GeoJsonLayer",
        gdf_modelos_plot.__geo_interface__,
        id="layer-modelos-base",
        stroked=True,
        filled=True,
        get_fill_color="properties.fill_color",
        get_line_color=[210, 210, 210, 90],
        line_width_min_pixels=0.5,
        pickable=True,
        auto_highlight=True,
        highlight_color=[255, 255, 0, 180]
    )

    camada_limite = pdk.Layer(
        "GeoJsonLayer",
        gdf_limite.__geo_interface__,
        id="layer-limite",
        stroked=True,
        filled=False,
        get_line_color=[30, 30, 30, 255],
        line_width_min_pixels=1.2,
        pickable=False
    )

    camadas_mapa = [camada_esri_base, camada_modelos, camada_limite]

    # Camadas opcionais (100% de opacidade) contorno cinza claro
    if mostrar_inferidos:
        camadas_mapa.append(
            pdk.Layer(
                "GeoJsonLayer",
                gdf_inferidos_plot.__geo_interface__,
                id="layer-inferidos",
                stroked=True,
                filled=True,
                get_fill_color="properties.fill_color",
                get_line_color=[180, 180, 180, 30], # Contorno cinza claro
                line_width_min_pixels=1.2,
                pickable=True,
                auto_highlight=True,
                highlight_color=[0, 255, 255, 255]
            )
        )

    if mostrar_medidos:
        camadas_mapa.append(
            pdk.Layer(
                "GeoJsonLayer",
                gdf_medidos_plot.__geo_interface__,
                id="layer-medidos",
                stroked=True,
                filled=True,
                get_fill_color="properties.fill_color",
                get_line_color=[180, 180, 180, 30], # Contorno cinza claro
                line_width_min_pixels=1.8,
                pickable=True,
                auto_highlight=True,
                highlight_color=[255, 0, 255, 255]
            )
        )

    # Corredores de transporte
    if mostrar_biarticulado:
        camadas_mapa.append(
            pdk.Layer(
                "GeoJsonLayer",
                gdf_biarticulado.__geo_interface__,
                id="layer-biarticulado",
                stroked=True,
                filled=False,
                get_line_color=hex_to_rgba("#0a0a0a", 255),
                line_width_min_pixels=2.5,
                pickable=False
            )
        )

    if mostrar_linha_verde:
        camadas_mapa.append(
            pdk.Layer(
                "GeoJsonLayer",
                gdf_linha_verde.__geo_interface__,
                id="layer-linha-verde",
                stroked=True,
                filled=False,
                get_line_color=hex_to_rgba("#009E60", 255),
                line_width_min_pixels=2.0,
                pickable=False
            )
        )

    if mostrar_contorno:
        camadas_mapa.append(
            pdk.Layer(
                "GeoJsonLayer",
                gdf_contorno.__geo_interface__,
                id="layer-contorno",
                stroked=True,
                filled=False,
                get_line_color=hex_to_rgba("#e9ed13", 255),
                line_width_min_pixels=2.0,
                pickable=False
            )
        )

    if mostrar_277:
        camadas_mapa.append(
            pdk.Layer(
                "GeoJsonLayer",
                gdf_277.__geo_interface__,
                id="layer-277",
                stroked=True,
                filled=False,
                get_line_color=hex_to_rgba("#5E17EB", 255),
                line_width_min_pixels=2.0,
                pickable=False
            )
        )

    if mostrar_comend:
        camadas_mapa.append(
            pdk.Layer(
                "GeoJsonLayer",
                gdf_comend.__geo_interface__,
                id="layer-comend",
                stroked=True,
                filled=False,
                get_line_color=hex_to_rgba("#dcdcdc", 255),
                line_width_min_pixels=2.0,
                pickable=False
            )
        )

    if mostrar_bairros:
        camadas_mapa.append(
            pdk.Layer(
                "GeoJsonLayer",
                gdf_bairros.__geo_interface__,
                id="layer-bairros",
                stroked=True,
                filled=False,
                get_line_color=[100, 100, 100, 160],
                line_width_min_pixels=0.8,
                pickable=False
            )
        )

    texto_unidade = f" {VARIAVEL_UNIDADE}" if VARIAVEL_UNIDADE else ""
    deck = pdk.Deck(
        layers=camadas_mapa,
        initial_view_state=view_state,
        map_style=None,
        tooltip={
            "html": (
                "<b>Layer:</b> {camada_origem}<br/>"
                f"<b>{VARIAVEL_LABEL}:</b> {{valor_formatado}}{texto_unidade}"
            ),
            "style": {
                "backgroundColor": "rgba(20, 20, 20, 0.88)",
                "color": "#ffffff",
                "fontFamily": "sans-serif",
                "fontSize": "11px",
                "padding": "6px 10px",
                "borderRadius": "4px"
            }
        }
    )

    # ==========================================================================
    # 6. LAYOUT PRINCIPAL: MAPA + LEGENDA + ESTATÍSTICAS
    # ==========================================================================
    col_mapa, col_graficos = st.columns([3, 2], gap="medium")

    with col_mapa:
        st.subheader("Comparison between observed and inferred data")
        st.pydeck_chart(deck, width="stretch")

        blocos_html = []
        for i, rotulo in enumerate(ROTULOS_CLASSES):
            r, g, b = cores_rgb[i]
            cor_rgb = f"rgb({int(r * 255)}, {int(g * 255)}, {int(b * 255)})"
            blocos_html.append(
                f"""
                <div style="flex: 1; text-align: center; margin: 0 2px;">
                    <div style="background: {cor_rgb}; height: 16px; border-radius: 3px; border: 1px solid #666;"></div>
                    <span style="font-size: 10px; color: #333; font-family: -apple-system, sans-serif; display: block; margin-top: 4px; font-weight: 500;">{rotulo}</span>
                </div>
                """
            )

        serie_limpa = serie_modelos.dropna()
        vmax_txt = f"{serie_limpa.max():.1f}" if not serie_limpa.empty else "N/A"
        unidade_txt = f" ({VARIAVEL_UNIDADE})" if VARIAVEL_UNIDADE else ""

        components.html(
            f"""
            <div style="font-family: sans-serif; padding: 10px 12px; background: rgba(248, 248, 248, 0.95); border-radius: 6px; border: 1px solid #dcdcdc;">
                <div style="display: flex; justify-content: space-between; margin-bottom: 8px; font-size: 13px; font-weight: 600; color: #222;">
                    <span>Speed-related risk{unidade_txt}: {VARIAVEL_LABEL}</span>
                    <span style="font-weight: normal; color: #666; font-size: 11px;"> 5 Classes</span>
                </div>
                <div style="display: flex; width: 100%;">{"".join(blocos_html)}</div>
            </div>
            """,
            height=90
        )

    with col_graficos:
        st.subheader(f"Distribution: {VARIAVEL_LABEL}")

        st.markdown(
            """
            <style>
            [data-testid="stMetricValue"] {
                font-size: 1.35rem !important;
                line-height: 1.2 !important;
            }
            [data-testid="stMetricLabel"] {
                font-size: 0.85rem !important;
            }
            </style>
            """,
            unsafe_allow_html=True
        )

        if not serie_limpa.empty:
            m1, m2, m3 = st.columns(3)
            m1.metric("Mean", f"{serie_limpa.mean():.2f}")
            m2.metric("Median", f"{serie_limpa.median():.2f}")
            m3.metric("Std Dev", f"{serie_limpa.std():.2f}")

            m4, m5, _ = st.columns(3)
            m4.metric("Minimum", f"{serie_limpa.min():.2f}")
            m5.metric("Maximum", f"{serie_limpa.max():.2f}")
        else:
            st.info("Sem valores numéricos válidos para exibir estatísticas.")

        with st.container(border=False):
            st.markdown("About the Database")
            st.markdown("""
- **V85 - Random Forest:** 85th percentile speed estimate for each segment.
- **Base Layer:** Visual contrast with active overlays.
- **Inferred / Measured:** Optional 100% opacity layers toggled via the sidebar.
- **Scope:** Municipality of Curitiba / Urban Limits.
            """)

    st.write("")
    st.image("https://github.com/raszeliga/nds-85/blob/main/logos/logos-juntas-2.jpg?raw=true", width=650)
