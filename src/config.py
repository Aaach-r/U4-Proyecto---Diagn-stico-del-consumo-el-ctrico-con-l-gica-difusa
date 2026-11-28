"""Constantes de configuración, enlaces oficiales y casos de prueba del proyecto."""

from __future__ import annotations

import pathlib

ROOT_DIR = pathlib.Path(__file__).resolve().parent.parent
DATA_DIR = ROOT_DIR / "data"
DATASET_CSV = DATA_DIR / "appliances_train.csv"
EVIDENCIAS_DIR = ROOT_DIR / "evidencias"
GRAFICAS_DIR = EVIDENCIAS_DIR / "graficas"
CAPTURAS_DIR = EVIDENCIAS_DIR / "capturas"
REPORTE_DIR = ROOT_DIR / "reporte"

# Enlaces oficiales especificados en el documento del proyecto
URL_MODELO_HF = "https://huggingface.co/amazon/chronos-bolt-tiny"
URL_DATASET_HF = "https://huggingface.co/datasets/hoangbang/smart-home-energy-prediction"
URL_DATASET_UCI = "https://archive.ics.uci.edu/dataset/374/appliances-energy-prediction"
URL_CFE_SOMOS = "https://app.cfe.mx/Libros/LIBRO_Somos_mas_que_ahorro.pdf"
URL_CFE_LUZ = "https://app.cfe.mx/Libros/LIBRO_se_hizo_la_luz.pdf"

MODEL_ID = "amazon/chronos-bolt-tiny"
DATASET_ID = "hoangbang/smart-home-energy-prediction"

# Parámetros temporales exigidos en la sección 2
CONTEXT_LENGTH = 144          # 144 lecturas consecutivas (24 horas en bloques de 10 min)
INTERVAL_MINUTES = 10         # Frecuencia del conjunto Appliances Energy Prediction
REFERENCE_DAYS = 14           # 14 días previos en la misma franja horaria
QUANTILE_LEVELS = (0.1, 0.5, 0.9)

# Casos históricos (Sección 6.1) — fechas en formato ISO equivalentes a DD/MM/YYYY HH:MM
CASOS_HISTORICOS = [
    {
        "id": "H1",
        "nombre": "H1 · Mañana",
        "corte_texto": "15/02/2016 06:50",
        "objetivo_texto": "15/02/2016 07:00",
        "corte_iso": "2016-02-15 06:50:00",
        "objetivo_iso": "2016-02-15 07:00:00",
    },
    {
        "id": "H2",
        "nombre": "H2 · Mediodía",
        "corte_texto": "15/03/2016 13:50",
        "objetivo_texto": "15/03/2016 14:00",
        "corte_iso": "2016-03-15 13:50:00",
        "objetivo_iso": "2016-03-15 14:00:00",
    },
    {
        "id": "H3",
        "nombre": "H3 · Tarde",
        "corte_texto": "15/04/2016 18:40",
        "objetivo_texto": "15/04/2016 18:50",
        "corte_iso": "2016-04-15 18:40:00",
        "objetivo_iso": "2016-04-15 18:50:00",
    },
]
