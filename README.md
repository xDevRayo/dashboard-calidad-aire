# 🌫️ ¿Qué tan limpio es el aire que respiramos en Colombia? – Dashboard interactivo

[![Streamlit App](https://static.streamlit.io/badges/streamlit_badge_black_white.svg)](https://calidad-aire-colombia-unad.streamlit.app)

**Dashboard publicado:** https://calidad-aire-colombia-unad.streamlit.app

## Descripción del proyecto

Este proyecto es la **Tarea 4** del curso *Programación para el Análisis de Datos* (UNAD). Convierte el análisis exploratorio de datos (EDA) de la Tarea 3 en un tablero interactivo hecho con **Streamlit**, pensado para personas que toman decisiones y no son especialistas en datos, como secretarías de ambiente o de salud y autoridades ambientales. No es un análisis nuevo: tiene los mismos datos, la misma limpieza y las mismas conclusiones, pero se pueden explorar con filtros y se explican en lenguaje sencillo.

El dataset es **Calidad del Aire en Colombia (Promedio Anual)**, publicado por el IDEAM en el portal de datos abiertos del Estado ([datos.gov.co, identificador `kekd-7v7h`](https://www.datos.gov.co/Ambiente-y-Desarrollo-Sostenible/Calidad-Del-Aire-En-Colombia-Promedio-Anual-/kekd-7v7h)). Cada fila resume un año de mediciones de una variable en una estación. El tablero se centra en el **material particulado PM2.5 y PM10** (exposición de 24 h): 3 561 registros anuales de 638 estaciones en 24 departamentos, entre 2011 y 2025.

Escogí este dataset porque son datos oficiales de mi país y porque combinan ubicación (departamento, región y coordenadas), tiempo (15 años) y tipo de estación (fija o indicativa). Además, el material particulado fino es uno de los principales riesgos ambientales para la salud (OMS, 2021), y Colombia tiene una meta concreta para 2030 (Resolución 2254 de 2017) contra la cual se puede medir el avance.

## Captura del dashboard

![Dashboard funcionando](img/dashboard_exploracion.png)

![Visualizaciones](img/dashboard_visualizaciones.png)

![Validación estadística](img/dashboard_validacion.png)

![Sección de hallazgos](img/dashboard_hallazgos.png)

## Contenido del tablero

| Sección | Qué muestra |
|---|---|
| **Resumen inicial** | Cuatro cifras clave para quien solo tiene un minuto |
| **Filtros (barra lateral)** | Contaminante (`selectbox`), región, departamento y tipo de estación (`multiselect`), rango de años y de concentración (`slider`) y opción de dejar solo los registros confiables (`checkbox`) |
| **📋 Exploración de datos** | Tabla filtrable (`st.dataframe`), métricas (`st.metric`): registros, media, desviación estándar, estaciones y % que supera la meta 2030. Descarga en CSV |
| **📊 Visualizaciones** | Cinco gráficos de la Tarea 3 que se actualizan con los filtros: tendencia por región, boxplot por región, promedio vs. días críticos, registros por departamento y media por región y tipo de estación |
| **🧪 Validación estadística** | Prueba t de Welch de la Tarea 3 (PM2.5 en estaciones fijas vs. indicativas) explicada sin jerga, y la misma prueba recalculada con los filtros activos |
| **💡 Hallazgos** | Narrativa para audiencia no técnica: ¿Qué analicé?, ¿Qué encontré?, ¿Qué significa? y ¿Qué recomendaría?, con dos gráficos de apoyo |

## Hallazgos principales del EDA

1. **El aire ha mejorado.** En las 38 estaciones que midieron 8 años o más, el PM2.5 bajó de ≈ 24 µg/m³ (2011-2013) a ≈ 16 µg/m³ (2023-2025). Cerca del 87 % de la caída se mantiene en las mismas estaciones, así que no se debe solo a la expansión de la red.
2. **Todavía no alcanza.** El 49,7 % de los registros de PM2.5 supera la meta nacional de 2030 (15 µg/m³), el 9 % supera la norma vigente (25 µg/m³) y el 99 % supera la guía de la OMS (5 µg/m³).
3. **La contaminación es local.** Los valores más altos se concentran en corredores urbanos e industriales (Valle de Aburrá, Sabana de Bogotá, Yumbo y municipios mineros de Boyacá y Cundinamarca). Donde el promedio anual es alto, los días críticos también son más intensos (correlación de 0,79, que muestra asociación, no causalidad).
4. **Las estaciones fijas registran algo más de PM2.5 que las indicativas** (16,4 frente a 14,5 µg/m³; t de Welch, p = 0,0097). La diferencia es pequeña y se explica por la ubicación: comparando estación por estación, deja de ser significativa (p = 0,31).
5. **Hay vacíos de información.** El 64 % de los registros es de la región Andina, la Orinoquía tiene muy pocas mediciones y la Amazonía no tiene ninguna.

## Estructura del repositorio

```
dashboard_calidad_aire/
├── app.py                        # Código del dashboard (Streamlit)
├── requirements.txt              # Librerías necesarias
├── README.md                     # Este documento
├── datos/
│   └── calidad_aire_colombia.csv # Dataset original del IDEAM (≈ 9 MB)
├── img/                          # Capturas de pantalla del dashboard
└── .streamlit/config.toml        # Tema visual
```

## Instalación y ejecución local

Requisitos: Python 3.10 o superior y Git.

1. Clonar el repositorio:
   ```bash
   git clone https://github.com/xDevRayo/dashboard-calidad-aire.git
   cd dashboard-calidad-aire
   ```
2. (Opcional) Crear y activar un entorno virtual:
   ```bash
   python -m venv .venv
   # Windows
   .venv\Scripts\activate
   # macOS / Linux
   source .venv/bin/activate
   ```
3. Instalar las dependencias:
   ```bash
   pip install -r requirements.txt
   ```
4. Ejecutar el dashboard:
   ```bash
   streamlit run app.py
   ```
5. Abrir en el navegador `http://localhost:8501`.

El dataset ya viene incluido en `datos/`. Si se quiere descargar de nuevo desde la fuente: <https://www.datos.gov.co/api/views/kekd-7v7h/rows.csv?accessType=DOWNLOAD> (guardarlo como `datos/calidad_aire_colombia.csv`).

## Autor

- **Estudiante:** Santiago Torres
- **Curso:** Programación para el Análisis de Datos (203008069A_2204), Grupo 2204
- **Programa:** Especialización en Ciencia de Datos y Analítica
- **Universidad:** Universidad Nacional Abierta y a Distancia (UNAD), ECBTI
- **Fecha:** diciembre de 2026

## Referencias

- IDEAM. (2025). *Calidad del aire en Colombia (promedio anual)* [Conjunto de datos]. Datos Abiertos Colombia.
- Ministerio de Ambiente y Desarrollo Sostenible. (2017). *Resolución 2254 de 2017*.
- World Health Organization. (2021). *WHO global air quality guidelines*.
- Streamlit. (2026). *Streamlit documentation*. https://docs.streamlit.io
