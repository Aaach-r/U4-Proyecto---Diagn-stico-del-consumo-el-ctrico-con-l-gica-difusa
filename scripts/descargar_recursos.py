"""Descarga el conjunto de datos de Hugging Face y el modelo Chronos-Bolt Tiny localmente.

Fuentes oficiales indicadas en el proyecto:
- Modelo: https://huggingface.co/amazon/chronos-bolt-tiny
- Datos: https://huggingface.co/datasets/hoangbang/smart-home-energy-prediction
- Ficha UCI: https://archive.ics.uci.edu/dataset/374/appliances-energy-prediction
"""

from __future__ import annotations

import pathlib
import sys

from datasets import load_dataset
import pandas as pd

ROOT_DIR = pathlib.Path(__file__).resolve().parent.parent
DATA_DIR = ROOT_DIR / "data"
OUTPUT_CSV = DATA_DIR / "appliances_train.csv"
DATASET_ID = "hoangbang/smart-home-energy-prediction"
MODEL_ID = "amazon/chronos-bolt-tiny"


def descargar_dataset() -> pathlib.Path:
    """Descarga la partición train del conjunto de datos y conserva date y Appliances."""
    DATA_DIR.mkdir(parents=True, exist_ok=True)
    print(f"[1/2] Descargando dataset '{DATASET_ID}' (partición train)...")
    ds = load_dataset(DATASET_ID, split="train")
    df = ds.to_pandas()
    print(f"      Columnas disponibles: {list(df.columns)}")
    print(f"      Filas descargadas: {len(df)}")

    # Guardar solo date y Appliances (las columnas requeridas por el proyecto)
    if "date" not in df.columns or "Appliances" not in df.columns:
        raise ValueError(
            f"El dataset no contiene las columnas esperadas 'date' y 'Appliances'. "
            f"Columnas encontradas: {list(df.columns)}"
        )

    df_clean = df[["date", "Appliances"]].copy()
    df_clean.to_csv(OUTPUT_CSV, index=False, encoding="utf-8")
    print(f"      Guardado en: {OUTPUT_CSV}")
    print(f"      Primeras 3 filas:\n{df_clean.head(3).to_string(index=False)}")
    print(f"      Últimas 3 filas:\n{df_clean.tail(3).to_string(index=False)}")
    return OUTPUT_CSV


def descargar_modelo() -> None:
    """Descarga y valida la carga local del modelo Chronos-Bolt Tiny."""
    print(f"\n[2/2] Descargando y verificando modelo '{MODEL_ID}'...")
    from chronos import BaseChronosPipeline

    pipeline = BaseChronosPipeline.from_pretrained(MODEL_ID, device_map="cpu")
    print(f"      Modelo cargado correctamente: {type(pipeline).__name__}")


def main() -> int:
    descargar_dataset()
    descargar_modelo()
    print("\nRecursos descargados y listos para ejecución local.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
