"""
Dashboard: Calidad del aire en Colombia (2011-2025)
---------------------------------------------------
Tarea 4 - Programación para el Análisis de Datos (UNAD, 203008069A_2204)
Autor: Santiago Torres - Grupo 2204

Extensión comunicativa del EDA de la Tarea 3 sobre el dataset
"Calidad del Aire en Colombia (Promedio Anual)" del IDEAM (datos.gov.co, kekd-7v7h).
Se usan los mismos datos, la misma limpieza y las mismas conclusiones, pero
presentados para una audiencia no técnica (tomadores de decisiones).

Ejecución local:  streamlit run app.py
"""

import unicodedata
from pathlib import Path

import numpy as np
import pandas as pd
import seaborn as sns
import streamlit as st
from matplotlib.figure import Figure  # API orientada a objetos: segura con varios usuarios a la vez
from scipy import stats

# ---------------------------------------------------------------------------
# 1. Configuración general y constantes
# ---------------------------------------------------------------------------
st.set_page_config(page_title="Calidad del aire en Colombia", page_icon="🌫️", layout="wide")
sns.set_theme(style="whitegrid", context="notebook")

RUTA_DATOS = Path(__file__).parent / "datos" / "calidad_aire_colombia.csv"

# Regiones naturales (misma agrupación de la Tarea 3)
REGIONES = {
    "Andina": ["ANTIOQUIA", "BOGOTA, D.C.", "BOYACA", "CALDAS", "CUNDINAMARCA", "HUILA",
               "NORTE DE SANTANDER", "QUINDIO", "RISARALDA", "SANTANDER", "TOLIMA"],
    "Caribe": ["ATLANTICO", "BOLIVAR", "CESAR", "CORDOBA", "LA GUAJIRA", "MAGDALENA", "SUCRE"],
    "Pacífica": ["CAUCA", "CHOCO", "NARINO", "VALLE DEL CAUCA"],
    "Orinoquía": ["ARAUCA", "CASANARE", "META"],
}
MAPA_REGION = {dep: reg for reg, deps in REGIONES.items() for dep in deps}

# Paletas que no se cruzan: una para región, otra para tipo de estación, neutros para referencias
COLOR_REGION = {"Andina": "#2e86c1", "Caribe": "#f39c12", "Pacífica": "#27ae60", "Orinoquía": "#c0392b"}
COLOR_TIPO = {"Fija": "#5d6d7e", "Indicativa": "#d4ac0d"}
COLOR_NEUTRO = "#333333"

# Referencias por contaminante (µg/m³, promedio anual): norma vigente y meta 2030
# de la Resolución 2254 de 2017; guía de la OMS (2021)
REFERENCIAS = {
    "PM2.5": {"norma": 25, "meta": 15, "oms": 5},
    "PM10": {"norma": 50, "meta": 30, "oms": 15},
}
NOMBRE_SIMPLE = {"PM2.5": "partículas finas (PM2.5)", "PM10": "partículas gruesas (PM10)"}


# ---------------------------------------------------------------------------
# 2. Funciones auxiliares
# ---------------------------------------------------------------------------
def fmt(valor: float, dec: int = 1) -> str:
    """Formato numérico en español: coma decimal y punto de miles (1.234,5)."""
    texto = f"{valor:,.{dec}f}"
    return texto.replace(",", "X").replace(".", ",").replace("X", ".")


def normalizar(texto: str) -> str:
    """Mayúsculas, sin espacios sobrantes y sin tildes: 'Bogotá, D.C.' -> 'BOGOTA, D.C.'."""
    texto = str(texto).upper().strip()
    return "".join(c for c in unicodedata.normalize("NFKD", texto) if not unicodedata.combining(c))


def explicar_p(p: float) -> str:
    """Traduce un p-valor a lenguaje común: qué tan fácil sería ver esa diferencia por casualidad
    si en realidad los dos grupos fueran iguales."""
    if p < 0.001:
        return "aparecería por casualidad menos de 1 vez en 1.000"
    if p < 0.01:
        return "aparecería por casualidad menos de 1 vez en 100"
    if p < 0.05:
        return "aparecería por casualidad menos de 5 veces en 100"
    return "podría aparecer con facilidad por pura casualidad"


def lineas_referencia(ax, ref: dict):
    """Dibuja el límite legal, la meta 2030 y la recomendación de la OMS."""
    ax.axhline(ref["norma"], color=COLOR_NEUTRO, ls="--", lw=1.2, label=f"Límite legal actual ({ref['norma']} µg/m³)")
    ax.axhline(ref["meta"], color="dimgray", ls="-.", lw=1.2, label=f"Meta 2030 ({ref['meta']} µg/m³)")
    ax.axhline(ref["oms"], color="gray", ls=":", lw=1.4, label=f"Recomendación OMS ({ref['oms']} µg/m³)")


def leyenda_abajo(ax, ncol=3):
    """Leyenda debajo del gráfico para que no tape los datos."""
    ax.legend(loc="upper center", bbox_to_anchor=(0.5, -0.2), ncol=ncol, fontsize=8, frameon=False)


# ---------------------------------------------------------------------------
# 3. Carga y limpieza (misma depuración de la Tarea 3, Parte 0). Se cachea.
# ---------------------------------------------------------------------------
@st.cache_data(show_spinner="Cargando y limpiando los datos del IDEAM...")
def cargar_datos() -> pd.DataFrame:
    df = pd.read_csv(RUTA_DATOS)
    df = df.drop_duplicates().reset_index(drop=True)                      # 45,5 % de filas repetidas
    df["Departamento"] = df["Nombre del Departamento"].map(normalizar)   # 49 variantes -> 24 departamentos
    df["Municipio"] = df["Nombre del Municipio"].map(normalizar)
    df.loc[df["Código del Municipio"] == 85001, "Departamento"] = "CASANARE"  # Yopal mal asignado a Arauca
    df["Región"] = df["Departamento"].map(MAPA_REGION)

    # Subconjunto comparable: PM2.5 y PM10 con exposición de 24 horas (µg/m³)
    df = df[df["Variable"].isin(["PM2.5", "PM10"]) & (df["Tiempo de exposición (horas)"] == 24)].copy()
    df["Año"] = df["Año"].astype(int)
    # Percentil 98 > 400 µg/m³: 2 errores de registro identificados en la Tarea 3
    df.loc[df["Percentil 98"] >= 400, "Percentil 98"] = np.nan
    return df


@st.cache_data
def resumen_global() -> dict:
    """Cifras fijas de la Tarea 3 (todos los datos de PM2.5). No dependen de los filtros,
    por eso se calculan una sola vez."""
    df = cargar_datos()
    p25 = df[df["Variable"] == "PM2.5"]

    # Prueba t de Welch de la Tarea 3: PM2.5 en estaciones fijas vs. indicativas
    fijas = p25.loc[p25["Tipo de Estación"] == "Fija", "Promedio"]
    indic = p25.loc[p25["Tipo de Estación"] == "Indicativa", "Promedio"]
    t = stats.ttest_ind(fijas, indic, equal_var=False)
    por_est = p25.groupby(["Estación", "Municipio", "Tipo de Estación"], as_index=False)["Promedio"].mean()
    t_est = stats.ttest_ind(por_est.loc[por_est["Tipo de Estación"] == "Fija", "Promedio"],
                            por_est.loc[por_est["Tipo de Estación"] == "Indicativa", "Promedio"],
                            equal_var=False)

    # Categorías de cumplimiento (Tarea 3, Parte 2)
    etiquetas = ["Más bajo\n(hasta 10)", "Cumple la meta\n(10 a 15)",
                 "Sobre la meta\n(15 a 25)", "Sobre el límite\nlegal (más de 25)"]
    categorias = (pd.cut(p25["Promedio"], bins=[0, 10, 15, 25, np.inf], labels=etiquetas, include_lowest=True)
                  .value_counts(normalize=True).sort_index() * 100)

    # Estaciones con al menos 8 años de mediciones (comparación más justa en el tiempo)
    anios = p25.groupby("Estación")["Año"].nunique()
    estables = anios[anios >= 8].index
    serie_estables = p25[p25["Estación"].isin(estables)].groupby("Año")["Promedio"].mean()

    return {
        "n_registros": len(df), "n_estaciones": df["Estación"].nunique(),
        "n_deptos": df["Departamento"].nunique(),
        "anio_min": int(df["Año"].min()), "anio_max": int(df["Año"].max()),
        "pct_meta": (p25["Promedio"] > 15).mean() * 100,
        "pct_norma": (p25["Promedio"] > 25).mean() * 100,
        "pct_oms": (p25["Promedio"] > 5).mean() * 100,
        "media_fijas": fijas.mean(), "media_indic": indic.mean(),
        "n_fijas": len(fijas), "n_indic": len(indic),
        "t": t.statistic, "p": t.pvalue, "p_estacion": t_est.pvalue,
        "categorias": categorias, "serie_estables": serie_estables, "n_estables": len(estables),
        "inicio_estables": serie_estables.loc[:2013].mean(), "fin_estables": serie_estables.loc[2023:].mean(),
    }


if not RUTA_DATOS.exists():
    st.error("No se encontró el archivo de datos `datos/calidad_aire_colombia.csv`. Verifique la instalación.")
    st.stop()

df = cargar_datos()
R = resumen_global()

# ---------------------------------------------------------------------------
# 4. Sidebar: filtros interactivos
# ---------------------------------------------------------------------------
with st.sidebar:
    st.header("🔎 Filtros")
    st.caption("Actualizan la exploración, las visualizaciones y la comparación con sus filtros. "
               "Los hallazgos generales usan siempre todos los datos.")

    contaminante = st.selectbox(
        "Contaminante", options=["PM2.5", "PM10"],
        format_func=lambda v: f"{v} – {NOMBRE_SIMPLE[v].split(' (')[0]}",
        help="PM2.5: partículas finas, las más dañinas porque llegan hasta los pulmones. "
             "PM10: partículas más gruesas (polvo, construcción).",
    )
    regiones = st.multiselect("Región del país", options=list(REGIONES), default=list(REGIONES))
    opciones_dep = sorted(d for r in regiones for d in REGIONES[r])
    deptos = st.multiselect("Departamento (opcional)", options=opciones_dep, placeholder="Todos",
                            help="Déjelo vacío para ver todos los departamentos de las regiones elegidas.")
    tipos = st.multiselect(
        "Tipo de estación", options=["Fija", "Indicativa"], default=["Fija", "Indicativa"],
        help="Fija: mide todo el año en el mismo sitio. Indicativa: campaña temporal de diagnóstico.",
    )
    rango_anios = st.slider("Años", R["anio_min"], R["anio_max"], (R["anio_min"], R["anio_max"]))

    base = df[df["Variable"] == contaminante]
    conc_max = float(np.ceil(base["Promedio"].max()))
    rango_conc = st.slider(
        "Concentración media anual (µg/m³)", min_value=0.0, max_value=conc_max,
        value=(0.0, conc_max), step=1.0, key=f"conc_{contaminante}",
        help="Permite, por ejemplo, ver solo las mediciones que superan el límite legal.",
    )
    solo_confiables = st.checkbox(
        "Solo mediciones con al menos 75 % del año medido", value=False,
        help="Algunas estaciones midieron pocos días; esta opción deja solo los datos más confiables.",
    )
    st.divider()
    st.caption("Fuente: IDEAM – datos.gov.co (kekd-7v7h). Límites: Resolución 2254 de 2017 y OMS (2021).")

# Aplicación de los filtros
filtro = (
    (df["Variable"] == contaminante)
    & df["Región"].isin(regiones)
    & df["Tipo de Estación"].isin(tipos)
    & df["Año"].between(*rango_anios)
    & df["Promedio"].between(*rango_conc)
)
if deptos:
    filtro &= df["Departamento"].isin(deptos)
if solo_confiables:
    filtro &= df["Representatividad Temporal"] >= 75
dff = df[filtro]
ref = REFERENCIAS[contaminante]
orden = [r for r in REGIONES if r in dff["Región"].unique()]  # regiones presentes, en orden fijo

# ---------------------------------------------------------------------------
# 5. Encabezado y mensaje principal (lo primero que ve un directivo)
# ---------------------------------------------------------------------------
st.title("🌫️ ¿Qué tan limpio es el aire que respiramos en Colombia?")
st.markdown(
    f"**Contaminación por material particulado (PM2.5 y PM10) en las estaciones de monitoreo del IDEAM, "
    f"{R['anio_min']}–{R['anio_max']}.** Dataset: *Calidad del Aire en Colombia (Promedio Anual)*, datos "
    f"abiertos del Gobierno de Colombia."
)
st.caption("Santiago Torres · Programación para el Análisis de Datos · UNAD · Grupo 2204")

with st.container(border=True):
    st.markdown("##### En resumen: el aire de Colombia mejora, pero todavía está lejos de ser sano (partículas finas, PM2.5)")
    m1, m2, m3, m4 = st.columns(4)
    m1.metric("Sobre la meta 2030", f"{fmt(R['pct_meta'], 0)} %",
              help="Porcentaje de mediciones anuales de PM2.5 por encima de 15 µg/m³, la meta del país para 2030.")
    m2.metric("Sobre lo que recomienda la OMS", f"{fmt(R['pct_oms'], 0)} %",
              help="La Organización Mundial de la Salud recomienda no pasar de 5 µg/m³ al año.")
    m3.metric("Nivel típico 2023-2025",
              f"{fmt(R['fin_estables'])} µg/m³", delta=f"{fmt(R['fin_estables'] - R['inicio_estables'])} desde 2011-2013",
              delta_color="inverse",
              help=f"Promedio de las {R['n_estables']} estaciones con al menos 8 años de mediciones.")
    m4.metric("Estaciones de medición", fmt(R["n_estaciones"], 0), help=f"En {R['n_deptos']} departamentos.")

st.caption(f"Con los filtros actuales se muestran **{fmt(len(dff), 0)}** de {fmt(len(base), 0)} mediciones anuales "
           f"de {contaminante}. *Medición anual* = el promedio de un año en una estación.")
if rango_conc != (0.0, conc_max):
    st.warning("Está filtrando por concentración: las cifras y gráficos describen solo ese rango de valores, "
               "no a todas las estaciones.")
if dff.empty:
    st.warning("No hay mediciones con la combinación de filtros elegida. Amplíe los filtros del panel izquierdo.")
    st.stop()

# Pestañas. Con ?seccion=hallazgos (o visualizaciones, validacion) en la URL se abre
# directamente esa sección: útil para compartir un enlace a una parte concreta.
SECCIONES = {"exploracion": "📋 Exploración de datos", "visualizaciones": "📊 Visualizaciones",
             "validacion": "🧪 Validación estadística", "hallazgos": "💡 Hallazgos"}
tab_exp, tab_vis, tab_est, tab_hal = st.tabs(
    list(SECCIONES.values()), default=SECCIONES.get(st.query_params.get("seccion", ""), None)
)

# ---------------------------------------------------------------------------
# 6. Sección: Exploración de datos (métricas + tabla filtrable)
# ---------------------------------------------------------------------------
with tab_exp:
    st.subheader(f"Exploración de datos – {NOMBRE_SIMPLE[contaminante]}")

    p25_, p75_ = dff["Promedio"].quantile([0.25, 0.75])
    c1, c2, c3, c4, c5 = st.columns(5)
    c1.metric("Mediciones anuales", fmt(len(dff), 0))
    c2.metric("Concentración media", f"{fmt(dff['Promedio'].mean())} µg/m³")
    c3.metric("Desviación estándar", f"{fmt(dff['Promedio'].std())} µg/m³" if len(dff) > 1 else "—",
              help=f"Qué tanto varían los valores alrededor de la media. En palabras simples: la mitad de las "
                   f"mediciones está entre {fmt(p25_)} y {fmt(p75_)} µg/m³.")
    c4.metric("Estaciones distintas", fmt(dff["Estación"].nunique(), 0))
    c5.metric("Sobre la meta 2030", f"{fmt((dff['Promedio'] > ref['meta']).mean() * 100, 0)} %",
              help=f"Porcentaje de mediciones por encima de la meta nacional para 2030 ({ref['meta']} µg/m³).")

    with st.expander("¿Cómo leer estas cifras?"):
        st.markdown(
            f"- **µg/m³** (microgramos por metro cúbico): cantidad de partículas en un metro cúbico de aire. "
            f"Más alto = aire más contaminado.\n"
            f"- Para {contaminante}, Colombia permite hoy hasta **{ref['norma']} µg/m³** al año, se comprometió a "
            f"bajar a **{ref['meta']} µg/m³** en 2030, y la Organización Mundial de la Salud recomienda no pasar de "
            f"**{ref['oms']} µg/m³**.\n"
            "- Cada fila de la tabla es una **medición anual**: el promedio de un año completo en una estación."
        )

    columnas = {
        "Año": "Año", "Estación": "Estación", "Municipio": "Municipio", "Departamento": "Departamento",
        "Región": "Región", "Tipo de Estación": "Tipo", "Promedio": "Media anual (µg/m³)",
        "Percentil 98": "Peores días – P98 (µg/m³)", "No. de datos": "Días medidos",
        "Representatividad Temporal": "% del año medido",
    }
    tabla = (dff[list(columnas)].rename(columns=columnas)
             .sort_values(["Año", "Media anual (µg/m³)"], ascending=[False, False]))
    st.dataframe(
        tabla, width="stretch", hide_index=True, height=380,
        column_config={
            "Año": st.column_config.NumberColumn(format="%d"),
            "Peores días – P98 (µg/m³)": st.column_config.NumberColumn(format="%.1f"),
            "% del año medido": st.column_config.NumberColumn(format="%.0f"),
            "Media anual (µg/m³)": st.column_config.ProgressColumn(
                format="%.1f", min_value=0, max_value=float(base["Promedio"].max())),  # escala fija
        },
    )
    st.download_button("⬇️ Descargar datos filtrados (CSV)", tabla.to_csv(index=False).encode("utf-8-sig"),
                       file_name=f"calidad_aire_{contaminante}_filtrado.csv", mime="text/csv")

# ---------------------------------------------------------------------------
# 7. Sección: Visualizaciones (gráficos de la Tarea 3, Parte 3, ahora filtrables)
# ---------------------------------------------------------------------------
with tab_vis:
    st.subheader("Visualizaciones")
    st.caption("Gráficos del análisis exploratorio (Tarea 3, Parte 3). Cambian según los filtros del panel izquierdo.")

    col_a, col_b = st.columns(2)

    # Gráfico 1 (T3 - Gráfico 7): tendencia temporal por región
    with col_a:
        solo_estables = st.checkbox("Comparar solo estaciones con 8 años o más de mediciones", value=False,
                                    help="La red creció con los años; usar las mismas estaciones hace la comparación más justa.")
        datos_t = dff
        if solo_estables:
            anios_est = dff.groupby("Estación")["Año"].nunique()
            datos_t = dff[dff["Estación"].isin(anios_est[anios_est >= 8].index)]
        tendencia = (datos_t.groupby(["Año", "Región"], as_index=False)
                     .agg(Promedio=("Promedio", "median"), estaciones=("Estación", "nunique")))
        tendencia = tendencia[tendencia["estaciones"] >= 3]  # año-región con < 3 estaciones no es representativo
        fig = Figure(figsize=(7, 5))
        ax = fig.subplots()
        if not tendencia.empty:
            sns.lineplot(data=tendencia, x="Año", y="Promedio", hue="Región", marker="o",
                         palette=COLOR_REGION, ax=ax)
        lineas_referencia(ax, ref)
        ax.set_title(f"¿Está mejorando el aire? Nivel típico de {contaminante} por año")
        ax.set_xlabel("Año")
        ax.set_ylabel("Concentración típica (µg/m³)")
        ax.set_ylim(bottom=0)
        leyenda_abajo(ax)
        fig.tight_layout()
        st.pyplot(fig)
        st.caption("Cada punto es el valor del medio (mediana) de las estaciones de esa región en ese año. Se omiten "
                   "los años con menos de 3 estaciones. Ojo: sin la casilla de arriba, la red cambia de un año a otro.")

    # Gráfico 2 (T3 - Gráfico 2): boxplot de la distribución por región
    with col_b:
        fig = Figure(figsize=(7, 5.4))
        ax = fig.subplots()
        sns.boxplot(data=dff, x="Región", y="Promedio", hue="Región", order=orden, palette=COLOR_REGION,
                    width=0.55, flierprops={"marker": "o", "markersize": 3}, legend=False, ax=ax)
        lineas_referencia(ax, ref)
        ax.set_title(f"¿Cómo se reparten los valores de {contaminante} en cada región?")
        ax.set_xlabel("Región")
        ax.set_ylabel("Concentración media anual (µg/m³)")
        leyenda_abajo(ax)
        fig.tight_layout()
        st.pyplot(fig)
        st.caption("La caja agrupa a la mitad de las mediciones anuales; la línea del medio es el valor típico; "
                   "los puntos sueltos son mediciones excepcionalmente altas.")

    col_c, col_d = st.columns(2)

    # Gráfico 3 (T3 - Gráfico 4): dispersión promedio vs. percentil 98
    with col_c:
        datos_disp = dff.dropna(subset=["Percentil 98"])
        fig = Figure(figsize=(7, 5))
        ax = fig.subplots()
        sns.scatterplot(data=datos_disp, x="Promedio", y="Percentil 98", hue="Tipo de Estación",
                        palette=COLOR_TIPO, alpha=0.6, s=25, ax=ax)
        if len(datos_disp) > 2:
            reg = stats.linregress(datos_disp["Promedio"], datos_disp["Percentil 98"])
            x = np.linspace(datos_disp["Promedio"].min(), datos_disp["Promedio"].max(), 50)
            ax.plot(x, reg.intercept + reg.slope * x, color=COLOR_NEUTRO, lw=2, label="Tendencia general")
        ax.set_title("Promedio del año frente a los peores días")
        ax.set_xlabel("Contaminación promedio del año (µg/m³)")
        ax.set_ylabel("Contaminación en los peores días (µg/m³)")
        leyenda_abajo(ax)
        fig.tight_layout()
        st.pyplot(fig)
        st.caption("“Peores días” = nivel que solo se supera en el 2 % de los días del año (unos 7 días). "
                   "Cada punto es una medición anual.")

    # Gráfico 4 (T3 - Gráfico 1): mediciones por departamento
    with col_d:
        frec = dff["Departamento"].value_counts().head(12).sort_values()
        fig = Figure(figsize=(7, 5))
        ax = fig.subplots()
        barras = ax.barh(frec.index, frec.values, color=[COLOR_REGION[MAPA_REGION[d]] for d in frec.index])
        ax.bar_label(barras, padding=3, fontsize=8)
        ax.set_title("¿Dónde se mide? Mediciones por departamento (12 con más datos)")
        ax.set_xlabel("Número de mediciones anuales")
        fig.tight_layout()
        st.pyplot(fig)
        reg_top = dff["Región"].value_counts(normalize=True)
        st.caption(f"Color = región. En esta selección, la región **{reg_top.index[0]}** aporta el "
                   f"{fmt(reg_top.iloc[0] * 100, 0)} % de las mediciones: el promedio refleja sobre todo a sus ciudades.")

    # Gráfico 5 (T3 - Gráfico 8a): media por región y tipo de estación
    fig = Figure(figsize=(12, 4.2))
    ax = fig.subplots()
    sns.barplot(data=dff, x="Región", y="Promedio", hue="Tipo de Estación", order=orden,
                hue_order=[t for t in ["Fija", "Indicativa"] if t in tipos],
                palette=COLOR_TIPO, errorbar=("ci", 95), capsize=0.08, ax=ax)
    ax.axhline(ref["meta"], color="dimgray", ls="-.", lw=1.2, label=f"Meta 2030 ({ref['meta']} µg/m³)")
    ax.set_title(f"Concentración media de {contaminante} por región y tipo de estación")
    ax.set_xlabel("Región")
    ax.set_ylabel("Concentración media (µg/m³)")
    ax.legend(fontsize=8, title="Tipo de estación", loc="upper left")
    fig.tight_layout()
    st.pyplot(fig)
    st.caption("La rayita negra sobre cada barra indica el margen de incertidumbre: si es muy larga, hay pocos "
               "datos y la cifra es poco confiable.")

# ---------------------------------------------------------------------------
# 8. Sección: Validación estadística (prueba t de Welch de la Tarea 3, Parte 1)
# ---------------------------------------------------------------------------
with tab_est:
    st.subheader("Validación estadística: ¿las estaciones fijas registran más contaminación que las temporales?")
    st.caption("Nota: La primera parte usa todos los datos de PM2.5 (resultado de la Tarea 3) y no cambia con los filtros.")
    st.markdown(
        "En la Tarea 3 comparé las mediciones de **PM2.5** de las estaciones **fijas** (miden todo el año en el "
        "mismo lugar) con las de las **indicativas** (campañas temporales). Para saber si la diferencia es real o "
        "producto del azar usé una **prueba t de Welch**, una prueba que compara los promedios de dos grupos."
    )
    dif = R["media_fijas"] - R["media_indic"]
    k1, k2, k3 = st.columns(3)
    k1.metric("Estaciones fijas – PM2.5 medio", f"{fmt(R['media_fijas'])} µg/m³", help=f"{fmt(R['n_fijas'], 0)} mediciones")
    k2.metric("Estaciones indicativas – PM2.5 medio", f"{fmt(R['media_indic'])} µg/m³", help=f"{fmt(R['n_indic'], 0)} mediciones")
    k3.metric("Diferencia", f"{fmt(dif)} µg/m³")

    with st.container(border=True):
        st.markdown(
            f"**Resultado (todos los datos, Tarea 3):** las mediciones de estaciones fijas tienen en promedio "
            f"**{fmt(dif)} µg/m³ más** que las de las indicativas. Si en realidad no hubiera ninguna diferencia, "
            f"una brecha así **{explicar_p(R['p'])}**. Por eso concluyo que la diferencia es real."
        )
        st.markdown(
            f"**¿Qué significa en la práctica?** La diferencia es **pequeña** ({fmt(dif)} µg/m³) y no se debe a que un "
            "tipo de equipo “mida más”. La explicación más probable es **dónde** están: las estaciones fijas se instalan "
            "en sitios con problemas conocidos (tráfico, industria) y miden muchos años seguidos, mientras que las "
            "indicativas hacen diagnósticos cortos en municipios pequeños. Cuando comparé **estación por estación** "
            f"(una cifra por estación), la diferencia {explicar_p(R['p_estacion'])}, así que ya no se puede afirmar. "
            "**Mensaje para decidir:** las estaciones fijas están bien ubicadas en los puntos críticos, pero no hay que "
            "suponer que una estación fija cualquiera siempre registra más que una temporal."
        )
    with st.expander("Ver detalle técnico (para analistas)"):
        st.markdown(
            f"- Prueba t de Welch (varianzas desiguales), α = 0,05. t = {fmt(R['t'], 2)}; p = {fmt(R['p'], 4)} → se rechaza H₀.\n"
            f"- n fijas = {R['n_fijas']}, n indicativas = {R['n_indic']}.\n"
            f"- A nivel de estación (promedio por estación): p = {fmt(R['p_estacion'], 2)} → no se rechaza H₀.\n"
            "- Complemento de la Tarea 3: chi-cuadrado entre tipo de estación y superar 15 µg/m³: χ² = 33,2; p ≈ 8×10⁻⁹ "
            "(52,9 % de las fijas vs. 29,1 % de las indicativas superan la meta 2030)."
        )

    # Versión dinámica de la prueba con los filtros actuales
    st.markdown("##### La misma comparación con los filtros que usted eligió")
    fijas_f = dff.loc[dff["Tipo de Estación"] == "Fija", "Promedio"]
    indic_f = dff.loc[dff["Tipo de Estación"] == "Indicativa", "Promedio"]
    if len(fijas_f) >= 5 and len(indic_f) >= 5:
        t_f = stats.ttest_ind(fijas_f, indic_f, equal_var=False)
        diferencia = fijas_f.mean() - indic_f.mean()
        mayor = "las fijas" if diferencia > 0 else "las indicativas"
        conclusion = ("**sí parece real**" if t_f.pvalue < 0.05 else "**no se puede distinguir del azar**")
        st.write(f"Con su selección ({contaminante}), {mayor} registran {fmt(abs(diferencia))} µg/m³ más. "
                 f"Si no hubiera diferencia real, una brecha así {explicar_p(t_f.pvalue)}: la diferencia {conclusion}.")

        fig = Figure(figsize=(10, 3.6))
        ax = fig.subplots()
        sns.kdeplot(data=dff, x="Promedio", hue="Tipo de Estación", fill=True, common_norm=False,
                    palette=COLOR_TIPO, alpha=0.4, cut=0, ax=ax)
        ax.axvline(ref["meta"], color="dimgray", ls="-.", lw=1)
        ax.text(ref["meta"], ax.get_ylim()[1] * 0.9, f" Meta 2030 ({ref['meta']} µg/m³)", fontsize=8, color="#555")
        ax.set_title("¿Dónde se concentran los valores de cada tipo de estación?")
        ax.set_xlabel(f"Concentración media anual de {contaminante} (µg/m³)")
        ax.set_ylabel("Frecuencia relativa")
        fig.tight_layout()
        st.pyplot(fig)
    else:
        st.write("Con los filtros actuales hay menos de 5 mediciones en alguno de los dos tipos de estación, "
                 "así que no es posible hacer la comparación.")

# ---------------------------------------------------------------------------
# 9. Sección: Hallazgos (narrativa para audiencia no técnica)
#    Usa todos los datos de PM2.5 para que las cifras coincidan con la Tarea 3.
#    El recuadro azul es el texto final del Ejercicio IA T4-C.
# ---------------------------------------------------------------------------
with tab_hal:
    st.subheader("Hallazgos: lo que dicen los datos, en palabras sencillas")
    st.caption("Nota: Esta sección resume todo el análisis (todos los datos) y no cambia con los filtros.")

    st.markdown(f"""
#### 1. ¿Qué analicé?
Revisé los reportes oficiales del IDEAM sobre la calidad del aire en Colombia entre {R['anio_min']} y {R['anio_max']}.
Me concentré en el **polvo invisible** que flota en el aire: partículas finas (PM2.5) y gruesas (PM10), tan pequeñas
que entran a los pulmones y están ligadas a enfermedades respiratorias y del corazón. Después de quitar información
repetida, trabajé con **{fmt(R['n_registros'], 0)} mediciones anuales** (el promedio de un año en una estación) de
**{fmt(R['n_estaciones'], 0)} estaciones** en {R['n_deptos']} departamentos.

#### 2. ¿Qué encontré?
- **El aire ha mejorado.** En las {R['n_estables']} estaciones con al menos 8 años de mediciones, el nivel típico de
  partículas finas bajó de unos **{fmt(R['inicio_estables'], 0)} a unos {fmt(R['fin_estables'], 0)} µg/m³**.
- **Pero todavía no es suficiente.** El **{fmt(R['pct_meta'], 0)} %** de las mediciones de partículas finas supera la
  meta que el país se fijó para 2030, y el **{fmt(R['pct_oms'], 0)} %** supera lo que recomienda la Organización
  Mundial de la Salud.
- **El problema está en lugares concretos.** Los valores más altos aparecen en corredores de tráfico e industria
  del Valle de Aburrá, la Sabana de Bogotá, Yumbo y municipios mineros de Boyacá y Cundinamarca.
- **Hay zonas sin información.** La Orinoquía tiene muy pocas mediciones y la Amazonía ninguna.
""")

    # Texto final del Ejercicio IA T4-C (relación promedio anual – días críticos)
    st.info(
        "**Donde el aire suele estar más sucio, los peores días también son más graves.** Comparé dos cifras de "
        "cada estación en cada año: su nivel promedio de partículas y el nivel de sus peores días (más o menos los "
        "7 días más contaminados del año). En las estaciones con promedio alto, los peores días casi siempre son "
        "también los más fuertes: cuando una estación tiene 10 µg/m³ más que otra en su promedio, sus peores días "
        "suelen estar unos 20 µg/m³ por encima. Esto muestra que las dos cosas **ocurren juntas, no que una cause "
        "la otra**: lo más probable es que ambas vengan de las mismas fuentes cercanas, como el tráfico pesado o la "
        "industria. **Qué hacer:** usar el promedio anual para decidir dónde actuar primero. Las zonas que superan "
        "15 µg/m³ (la meta del país para 2030) deberían tener un plan de alerta para los días críticos. Pero el "
        "promedio no basta: algunas estaciones con promedio moderado tienen picos altos, así que conviene vigilar "
        "los dos indicadores."
    )

    v1, v2 = st.columns(2)
    # Visualización narrativa 1: cumplimiento de la meta 2030
    with v1:
        cat = R["categorias"]
        fig = Figure(figsize=(6.5, 4.3))
        ax = fig.subplots()
        barras = ax.bar(cat.index, cat.values, color=["#27ae60", "#f4d03f", "#e67e22", "#922b21"])
        ax.bar_label(barras, labels=[f"{fmt(v, 0)} %" for v in cat.values], padding=3, fontweight="bold")
        ax.set_title("La mitad de las mediciones no cumple la meta del país para 2030")
        ax.set_ylabel("% de las mediciones anuales")
        ax.set_xlabel("Nivel de partículas finas en el año (µg/m³)")
        ax.tick_params(axis="x", labelsize=8)
        ax.set_ylim(0, cat.max() * 1.2)
        fig.tight_layout()
        st.pyplot(fig)
        st.caption("Verde y amarillo cumplen la meta 2030 (15 µg/m³); naranja y rojo no la cumplen. "
                   "Ninguna categoría alcanza todavía la recomendación de la OMS (5 µg/m³).")

    # Visualización narrativa 2: evolución en estaciones de larga duración
    with v2:
        serie = R["serie_estables"]
        fig = Figure(figsize=(6.5, 4.3))
        ax = fig.subplots()
        ax.plot(serie.index, serie.values, marker="o", color="#2471a3", lw=2.5)
        ax.axhline(15, color="dimgray", ls="-.", lw=1.2)
        ax.text(serie.index.min(), 15.4, "Meta del país para 2030", fontsize=8, color="#555")
        ax.axhline(5, color="gray", ls=":", lw=1.4)
        ax.text(serie.index.min(), 5.4, "Recomendación de la OMS", fontsize=8, color="#555")
        ax.set_title("El aire mejora, pero aún está lejos de lo recomendado")
        ax.set_ylabel("Partículas finas en el aire (µg/m³)")
        ax.set_xlabel("Año")
        ax.set_ylim(0, max(27, serie.max() * 1.1))
        ax.set_xticks(range(serie.index.min(), serie.index.max() + 1, 2))
        fig.tight_layout()
        st.pyplot(fig)
        st.caption(f"Promedio de las {R['n_estables']} estaciones con al menos 8 años de mediciones, para comparar "
                   "de forma más justa a lo largo del tiempo.")

    st.markdown(f"""
#### 3. ¿Qué significa?
- La mejora se mantiene también en las estaciones que llevan muchos años midiendo, así que no parece explicarse
  solo por haber instalado estaciones nuevas en ciudades más limpias.
- Cumplir la norma actual no equivale a tener aire sano: el límite legal (25 µg/m³) es **cinco veces** más alto que
  lo que recomienda la OMS (5 µg/m³).
- Las zonas con promedio alto también sufren los peores días, por lo que concentran el mayor riesgo para la salud.
- Sin estaciones en buena parte del país, no se puede afirmar nada sobre el aire que respira esa población.

#### 4. ¿Qué recomendaría?
1. **Priorizar planes de descontaminación** en los municipios con mediciones sobre el límite legal y picos altos
   (Valle de Aburrá, Sabana de Bogotá, Yumbo, corredor minero de Boyacá).
2. **Vigilar los dos indicadores** (promedio anual y peores días) y activar alertas de salud cuando el promedio de
   una zona supere 15 µg/m³.
3. **Instalar estaciones** en la Orinoquía, la Amazonía y el Pacífico, y exigir que cada estación mida al menos el
   75 % del año para que sus datos sean confiables.
4. **Usar la meta de 2030 —y no el límite actual— como referencia** para medir el avance de cada ciudad.
""")

    with st.expander("Acerca del análisis (limitaciones)"):
        st.markdown(
            "- Los datos son **promedios anuales**; no muestran las variaciones del día a día ni por temporadas.\n"
            "- Los porcentajes se refieren a **mediciones anuales de estaciones**, no a número de personas expuestas.\n"
            "- Casi la mitad de las mediciones cubre menos del 75 % del año; puede excluirlas en el panel izquierdo.\n"
            "- Análisis técnico completo: notebook de la Tarea 3 (EDA) – UNAD, 2026."
        )
