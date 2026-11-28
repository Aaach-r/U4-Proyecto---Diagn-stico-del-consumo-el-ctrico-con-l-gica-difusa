"""Carga, ordenamiento y validación temporal del histórico de consumo eléctrico."""

from __future__ import annotations

from dataclasses import dataclass, field
import pathlib
from typing import Optional

import numpy as np
import pandas as pd

from .config import CONTEXT_LENGTH, DATASET_CSV, INTERVAL_MINUTES, REFERENCE_DAYS


@dataclass
class VentanaHistorica:
    """Resultado de extraer el contexto de 144 lecturas y la referencia de 14 días."""

    corte_solicitado: pd.Timestamp
    corte_utilizado: pd.Timestamp
    objetivo: pd.Timestamp
    corte_ajustado: bool = False
    motivo_ajuste: Optional[str] = None

    historial_suficiente: bool = False
    mensaje_historial: str = ""
    contexto_fechas: list[pd.Timestamp] = field(default_factory=list)
    contexto_valores: list[float] = field(default_factory=list)
    ultima_lectura: Optional[float] = None

    referencia_disponible: bool = False
    dias_referencia_encontrados: int = 0
    referencia_completa_14d: bool = False
    referencia_fechas: list[pd.Timestamp] = field(default_factory=list)
    referencia_valores: list[float] = field(default_factory=list)
    consumo_habitual: Optional[float] = None
    mensaje_referencia: str = ""

    # Se reserva estrictamente para evaluación posterior al pronóstico y prioridad
    lectura_real: Optional[float] = None


def cargar_historico(csv_path: pathlib.Path | str = DATASET_CSV) -> pd.DataFrame:
    """Carga el CSV del histórico, parsea 'date' tal como aparece y ordena cronológicamente."""
    path = pathlib.Path(csv_path)
    if not path.exists():
        raise FileNotFoundError(
            f"No se encontró el archivo histórico en '{path}'. "
            "Ejecute primero: python scripts/descargar_recursos.py"
        )

    df = pd.read_csv(path)
    if "date" not in df.columns or "Appliances" not in df.columns:
        raise ValueError("El archivo histórico debe contener las columnas 'date' y 'Appliances'.")

    df = df[["date", "Appliances"]].copy()
    df["date"] = pd.to_datetime(df["date"], errors="raise")
    df["Appliances"] = pd.to_numeric(df["Appliances"], errors="coerce")
    df = df.dropna(subset=["date", "Appliances"])
    df = df.sort_values("date", kind="mergesort").drop_duplicates(subset=["date"], keep="first")
    df = df.reset_index(drop=True)
    return df


def _construir_mapa_serie(df: pd.DataFrame) -> dict[pd.Timestamp, float]:
    """Construye un diccionario rápido timestamp -> valor Appliances en Wh."""
    return dict(zip(df["date"], df["Appliances"].astype(float)))


def evaluar_corte(
    df: pd.DataFrame,
    corte_ts: pd.Timestamp | str,
    *,
    estricto_14_dias: bool = True,
    serie_map: Optional[dict[pd.Timestamp, float]] = None,
) -> VentanaHistorica:
    """Extrae las 144 lecturas consecutivas hasta `corte_ts` y la mediana de los 14 días previos.

    No utiliza la lectura real del intervalo objetivo para calcular el contexto ni la referencia;
    dicha lectura solo se almacena en `lectura_real` para la evaluación posterior.
    """
    corte = pd.Timestamp(corte_ts)
    objetivo = corte + pd.Timedelta(minutes=INTERVAL_MINUTES)
    mapa = serie_map if serie_map is not None else _construir_mapa_serie(df)

    resultado = VentanaHistorica(
        corte_solicitado=corte,
        corte_utilizado=corte,
        objetivo=objetivo,
    )

    # 1. Verificar 144 lecturas consecutivas cada 10 minutos terminando en `corte`
    paso = pd.Timedelta(minutes=INTERVAL_MINUTES)
    fechas_contexto = [corte - paso * i for i in range(CONTEXT_LENGTH - 1, -1, -1)]
    faltantes_ctx = [ts for ts in fechas_contexto if ts not in mapa]

    if faltantes_ctx:
        resultado.historial_suficiente = False
        resultado.mensaje_historial = (
            f"Historial insuficiente: faltan {len(faltantes_ctx)} de las {CONTEXT_LENGTH} "
            f"lecturas consecutivas requeridas hasta {corte.strftime('%d/%m/%Y %H:%M')}."
        )
    else:
        valores_ctx = [float(mapa[ts]) for ts in fechas_contexto]
        resultado.historial_suficiente = True
        resultado.contexto_fechas = fechas_contexto
        resultado.contexto_valores = valores_ctx
        resultado.ultima_lectura = valores_ctx[-1]
        resultado.mensaje_historial = (
            f"Historial completo: {CONTEXT_LENGTH} lecturas consecutivas desde "
            f"{fechas_contexto[0].strftime('%d/%m/%Y %H:%M')} hasta "
            f"{fechas_contexto[-1].strftime('%d/%m/%Y %H:%M')}."
        )

    # 2. Calcular consumo habitual con la mediana de la misma franja del intervalo objetivo
    #    en los 14 días previos: objetivo - 1d, objetivo - 2d, ..., objetivo - 14d
    fechas_ref_esperadas = [objetivo - pd.Timedelta(days=d) for d in range(1, REFERENCE_DAYS + 1)]
    fechas_ref_presentes = [ts for ts in fechas_ref_esperadas if ts in mapa]
    valores_ref = [float(mapa[ts]) for ts in fechas_ref_presentes]

    resultado.dias_referencia_encontrados = len(valores_ref)
    resultado.referencia_fechas = sorted(fechas_ref_presentes)
    resultado.referencia_valores = [float(mapa[ts]) for ts in resultado.referencia_fechas]
    resultado.referencia_completa_14d = len(valores_ref) == REFERENCE_DAYS

    if estricto_14_dias and not resultado.referencia_completa_14d:
        resultado.referencia_disponible = False
        resultado.consumo_habitual = None
        resultado.mensaje_referencia = (
            f"Referencia incompleta: solo se encontraron {len(valores_ref)}/{REFERENCE_DAYS} "
            f"lecturas en la franja {objetivo.strftime('%H:%M')} durante los {REFERENCE_DAYS} días previos."
        )
    elif not valores_ref:
        resultado.referencia_disponible = False
        resultado.consumo_habitual = None
        resultado.mensaje_referencia = (
            f"Sin referencia: no hay lecturas previas en la franja {objetivo.strftime('%H:%M')}."
        )
    else:
        mediana = float(np.median(valores_ref))
        resultado.consumo_habitual = mediana
        if mediana <= 0:
            resultado.referencia_disponible = False
            resultado.mensaje_referencia = (
                "La referencia habitual vale cero o es inválida; la prioridad queda sin calcular."
            )
        else:
            resultado.referencia_disponible = True
            resultado.mensaje_referencia = (
                f"Referencia habitual = {mediana:.2f} Wh (mediana de {len(valores_ref)} días previos "
                f"en la franja {objetivo.strftime('%H:%M')})."
            )

    # 3. Reservar lectura real para comparación posterior
    if objetivo in mapa:
        resultado.lectura_real = float(mapa[objetivo])

    return resultado


def resolver_corte_historico(
    df: pd.DataFrame,
    corte_solicitado: pd.Timestamp | str,
    *,
    requerir_lectura_real: bool = True,
) -> VentanaHistorica:
    """Evalúa un corte solicitado y, si incumple condiciones de sección 6.1, busca el siguiente válido.

    Condiciones de validez (Sección 6.1):
    - Continuidad exacta de las 144 lecturas consecutivas hasta el corte.
    - Disponibilidad de una lectura de la franja objetivo en cada uno de los 14 días previos.
    - Consumo habitual > 0.
    - (Si `requerir_lectura_real=True`) Existencia de la lectura real del intervalo objetivo.
    """
    corte_ts = pd.Timestamp(corte_solicitado)
    mapa = _construir_mapa_serie(df)
    evaluacion_inicial = evaluar_corte(df, corte_ts, estricto_14_dias=True, serie_map=mapa)

    es_valido_inicial = (
        evaluacion_inicial.historial_suficiente
        and evaluacion_inicial.referencia_completa_14d
        and evaluacion_inicial.referencia_disponible
        and (not requerir_lectura_real or evaluacion_inicial.lectura_real is not None)
    )
    if es_valido_inicial:
        return evaluacion_inicial

    motivos = []
    if not evaluacion_inicial.historial_suficiente:
        motivos.append(evaluacion_inicial.mensaje_historial)
    if not evaluacion_inicial.referencia_completa_14d or not evaluacion_inicial.referencia_disponible:
        motivos.append(evaluacion_inicial.mensaje_referencia)
    if requerir_lectura_real and evaluacion_inicial.lectura_real is None:
        motivos.append(
            f"Falta la lectura real del intervalo objetivo {evaluacion_inicial.objetivo.strftime('%d/%m/%Y %H:%M')}."
        )
    motivo_resumen = " ".join(motivos)

    candidatos = df.loc[df["date"] > corte_ts, "date"].tolist()
    for candidato in candidatos:
        ev = evaluar_corte(df, candidato, estricto_14_dias=True, serie_map=mapa)
        valido = (
            ev.historial_suficiente
            and ev.referencia_completa_14d
            and ev.referencia_disponible
            and (not requerir_lectura_real or ev.lectura_real is not None)
        )
        if valido:
            ev.corte_solicitado = corte_ts
            ev.corte_ajustado = True
            ev.motivo_ajuste = (
                f"El corte solicitado ({corte_ts.strftime('%d/%m/%Y %H:%M')}) incumplió las condiciones: "
                f"{motivo_resumen} Se seleccionó el siguiente corte válido: "
                f"{ev.corte_utilizado.strftime('%d/%m/%Y %H:%M')}."
            )
            return ev

    # Si ningún corte posterior es válido, devolvemos el diagnóstico del corte original
    return evaluacion_inicial
