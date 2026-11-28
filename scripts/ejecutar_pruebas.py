"""Ejecuta todas las pruebas del proyecto (H1–H3, C1–C5, C6 traslape y casos borde).

Genera:
- evidencias/registros_ejecucion.txt : registro legible y completo de ejecución
- evidencias/resultados_pruebas.json : resultados estructurados para el reporte
- evidencias/graficas/*.png          : gráficas de funciones de pertenencia, superficie y cortes H1–H3
"""

from __future__ import annotations

import datetime
import json
import pathlib
import sys

import matplotlib.pyplot as plt

ROOT_DIR = pathlib.Path(__file__).resolve().parent.parent
if str(ROOT_DIR) not in sys.path:
    sys.path.insert(0, str(ROOT_DIR))

from src.cfe_rules import HechosAparatos
from src.config import CASOS_HISTORICOS, DATASET_CSV, EVIDENCIAS_DIR, GRAFICAS_DIR
from src.data_loader import cargar_historico
from src.diagnostic import (
    ResultadoDiagnostico,
    diagnosticar_controlado,
    diagnosticar_corte_historico,
    obtener_casos_controlados_oficiales,
)
from src.forecaster import PronosticadorChronos
from src.plotting import (
    graficar_comparacion_errores,
    graficar_funciones_pertenencia,
    graficar_pronostico_historico,
    graficar_superficie_sugeno,
)


def _serializar_diagnostico(diag: ResultadoDiagnostico) -> dict:
    data: dict = {
        "caso_id": diag.caso_id,
        "titulo": diag.titulo,
        "modo": diag.modo,
        "p10": round(diag.p10, 4) if diag.p10 is not None else None,
        "p50": round(diag.p50, 4) if diag.p50 is not None else None,
        "p90": round(diag.p90, 4) if diag.p90 is not None else None,
        "referencia": round(diag.referencia, 4) if diag.referencia is not None else None,
        "mensaje_error_prioridad": diag.mensaje_error_prioridad,
        "lectura_real": round(diag.lectura_real, 4) if diag.lectura_real is not None else None,
        "ultima_lectura": round(diag.ultima_lectura, 4) if diag.ultima_lectura is not None else None,
        "error_absoluto_chronos": (
            round(diag.error_absoluto_chronos, 4) if diag.error_absoluto_chronos is not None else None
        ),
        "error_absoluto_ultima_lectura": (
            round(diag.error_absoluto_ultima_lectura, 4)
            if diag.error_absoluto_ultima_lectura is not None
            else None
        ),
    }
    if diag.ventana is not None:
        data["ventana"] = {
            "corte_solicitado": diag.ventana.corte_solicitado.strftime("%d/%m/%Y %H:%M"),
            "corte_utilizado": diag.ventana.corte_utilizado.strftime("%d/%m/%Y %H:%M"),
            "objetivo": diag.ventana.objetivo.strftime("%d/%m/%Y %H:%M"),
            "corte_ajustado": diag.ventana.corte_ajustado,
            "motivo_ajuste": diag.ventana.motivo_ajuste,
            "historial_suficiente": diag.ventana.historial_suficiente,
            "dias_referencia_encontrados": diag.ventana.dias_referencia_encontrados,
            "referencia_valores_14d": diag.ventana.referencia_valores,
        }
    if diag.sugeno is not None:
        s = diag.sugeno
        data["sugeno"] = {
            "exceso_pct": round(s.exceso_pct, 4),
            "amplitud_pct": round(s.amplitud_pct, 4),
            "grados_exceso": {k: round(v, 4) for k, v in s.grados_exceso.items()},
            "grados_amplitud": {k: round(v, 4) for k, v in s.grados_amplitud.items()},
            "reglas_activadas": [
                {
                    "id": r.id,
                    "exceso": r.termino_exceso,
                    "amplitud": r.termino_amplitud,
                    "mu_exceso": round(r.mu_exceso, 4),
                    "mu_amplitud": round(r.mu_amplitud, 4),
                    "w": round(r.fuerza_activacion, 4),
                    "z": r.constante_z,
                    "wz": round(r.aporte_ponderado, 4),
                }
                for r in s.reglas_activadas
            ],
            "suma_fuerzas": round(s.suma_fuerzas, 4),
            "suma_ponderada": round(s.suma_ponderada, 4),
            "prioridad": round(s.prioridad, 4),
            "nivel": s.nivel,
            "interpretacion": s.interpretacion,
        }
    if diag.recomendaciones is not None:
        r = diag.recomendaciones
        data["recomendaciones"] = {
            "aplicables": [
                {
                    "id": e.regla.id,
                    "equipo_habito": e.regla.equipo_habito,
                    "grado_activacion": round(e.grado_activacion, 4),
                    "detalle": e.detalle,
                    "accion": e.regla.accion,
                    "fuente": f"{e.regla.fuente_documento} — {e.regla.fuente_pagina_seccion}",
                }
                for e in r.aplicables
            ],
            "pendientes_confirmacion": [
                {
                    "id": e.regla.id,
                    "equipo_habito": e.regla.equipo_habito,
                    "datos_faltantes": e.datos_faltantes,
                    "accion_confirmacion": e.accion_confirmacion,
                }
                for e in r.pendientes_confirmacion
            ],
            "no_aplicables": [e.regla.id for e in r.no_aplicables],
        }
    data["resumen_texto"] = diag.resumen_texto
    return data


def main() -> int:
    EVIDENCIAS_DIR.mkdir(parents=True, exist_ok=True)
    GRAFICAS_DIR.mkdir(parents=True, exist_ok=True)

    logs: list[str] = []
    ahora = datetime.datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    logs.append("=" * 88)
    logs.append("REGISTRO DE EJECUCIÓN — DIAGNÓSTICO DEL CONSUMO ELÉCTRICO CON LÓGICA DIFUSA")
    logs.append(f"Fecha y hora de ejecución local: {ahora}")
    logs.append("=" * 88)

    df = cargar_historico(DATASET_CSV)
    logs.append(
        f"Histórico cargado: {len(df)} lecturas ({df['date'].min()} a {df['date'].max()}), "
        "ordenadas cronológicamente cada 10 minutos."
    )

    modelo = PronosticadorChronos()
    logs.append(f"Modelo de pronóstico cargado localmente: {modelo.model_id} (CPU).\n")

    # 1. PRUEBAS HISTÓRICAS H1–H3
    logs.append("#" * 88)
    logs.append("SECCIÓN 6.1 — PRUEBAS HISTÓRICAS (H1–H3)")
    logs.append("#" * 88)

    resultados_h: list[ResultadoDiagnostico] = []
    for cfg in CASOS_HISTORICOS:
        diag = diagnosticar_corte_historico(
            df=df,
            pronosticador=modelo,
            caso_id=cfg["id"],
            titulo=cfg["nombre"],
            corte_solicitado=cfg["corte_iso"],
            hechos=None,
            permitir_ajuste_corte=True,
        )
        resultados_h.append(diag)
        logs.append("\n" + diag.resumen_texto)
        if diag.sugeno is not None:
            logs.append(f"  Grados Exceso  : { {k: round(v, 4) for k, v in diag.sugeno.grados_exceso.items()} }")
            logs.append(f"  Grados Amplitud: { {k: round(v, 4) for k, v in diag.sugeno.grados_amplitud.items()} }")
            logs.append(
                f"  Promedio ponderado: {diag.sugeno.suma_ponderada:.4f} / "
                f"{diag.sugeno.suma_fuerzas:.4f} = {diag.sugeno.prioridad:.2f}"
            )
        fig = graficar_pronostico_historico(diag, save_path=GRAFICAS_DIR / f"historico_{cfg['id'].lower()}.png")
        plt.close(fig)

    # 2. PRUEBAS CONTROLADAS C1–C5 + C6 (TRASLAPE)
    logs.append("\n" + "#" * 88)
    logs.append("SECCIÓN 6.2 — PRUEBAS CONTROLADAS (C1–C5 Y CASO DE TRASLAPE C6)")
    logs.append("#" * 88)

    resultados_c: list[ResultadoDiagnostico] = []
    for caso in obtener_casos_controlados_oficiales():
        diag = diagnosticar_controlado(
            caso_id=caso["id"],
            titulo=caso["titulo"],
            p10=caso["p10"],
            p50=caso["p50"],
            p90=caso["p90"],
            referencia=caso["referencia"],
            hechos=caso["hechos"],
        )
        resultados_c.append(diag)
        logs.append("\n" + diag.resumen_texto)
        if diag.sugeno is not None:
            logs.append(f"  Grados Exceso  : { {k: round(v, 4) for k, v in diag.sugeno.grados_exceso.items()} }")
            logs.append(f"  Grados Amplitud: { {k: round(v, 4) for k, v in diag.sugeno.grados_amplitud.items()} }")
            logs.append(
                f"  Promedio ponderado: {diag.sugeno.suma_ponderada:.4f} / "
                f"{diag.sugeno.suma_fuerzas:.4f} = {diag.sugeno.prioridad:.4f}"
            )

    # 3. VALIDACIONES DE CASOS BORDE (SECCIÓN 3)
    logs.append("\n" + "#" * 88)
    logs.append("VALIDACIONES DE CASOS BORDE (SECCIÓN 3)")
    logs.append("#" * 88)
    diag_hist_insuf = diagnosticar_corte_historico(
        df=df,
        pronosticador=modelo,
        caso_id="BORDE-HIST",
        titulo="Borde · Historial insuficiente (< 144 lecturas)",
        corte_solicitado="2016-01-11 20:00:00",
        hechos=HechosAparatos(electronicos_standby_cantidad=2),
        permitir_ajuste_corte=False,
    )
    diag_ref_cero = diagnosticar_controlado(
        caso_id="BORDE-REF0",
        titulo="Borde · Referencia igual a cero",
        p10=50.0,
        p50=80.0,
        p90=110.0,
        referencia=0.0,
        hechos=HechosAparatos(ac_encendido="si", ac_temperatura_c=21.0),
    )
    logs.append("\n" + diag_hist_insuf.resumen_texto)
    logs.append("\n" + diag_ref_cero.resumen_texto)

    # 4. GRÁFICAS GENERALES DEL DISEÑO Y COMPARACIÓN
    fig_mfs = graficar_funciones_pertenencia(save_path=GRAFICAS_DIR / "funciones_pertenencia.png")
    plt.close(fig_mfs)

    c6 = next(r for r in resultados_c if r.caso_id == "C6")
    fig_c6 = graficar_funciones_pertenencia(
        save_path=GRAFICAS_DIR / "comprobacion_manual_c6.png",
        punto_exceso=c6.sugeno.exceso_pct if c6.sugeno else None,
        punto_amplitud=c6.sugeno.amplitud_pct if c6.sugeno else None,
        etiqueta_punto="C6 · Traslape",
    )
    plt.close(fig_c6)

    puntos_superficie = []
    for r in resultados_h:
        if r.sugeno is not None:
            puntos_superficie.append((r.caso_id, r.sugeno.exceso_pct, r.sugeno.amplitud_pct))
    for r in resultados_c:
        if r.caso_id in {"C1", "C2", "C3", "C6"} and r.sugeno is not None:
            puntos_superficie.append((r.caso_id, r.sugeno.exceso_pct, r.sugeno.amplitud_pct))

    fig_sup = graficar_superficie_sugeno(
        save_path=GRAFICAS_DIR / "superficie_sugeno.png",
        puntos=puntos_superficie,
    )
    plt.close(fig_sup)

    fig_err = graficar_comparacion_errores(
        resultados_h,
        save_path=GRAFICAS_DIR / "comparacion_errores_h1_h3.png",
    )
    plt.close(fig_err)

    # Guardar archivos de evidencia
    texto_log = "\n".join(logs) + "\n"
    log_path = EVIDENCIAS_DIR / "registros_ejecucion.txt"
    log_path.write_text(texto_log, encoding="utf-8")

    json_payload = {
        "generado_en": ahora,
        "dataset_filas": len(df),
        "dataset_rango": [str(df["date"].min()), str(df["date"].max())],
        "historicos": [_serializar_diagnostico(r) for r in resultados_h],
        "controlados": [_serializar_diagnostico(r) for r in resultados_c],
        "bordes": [
            _serializar_diagnostico(diag_hist_insuf),
            _serializar_diagnostico(diag_ref_cero),
        ],
    }
    json_path = EVIDENCIAS_DIR / "resultados_pruebas.json"
    json_path.write_text(json.dumps(json_payload, indent=2, ensure_ascii=False), encoding="utf-8")

    print(texto_log)
    print(f"Evidencias guardadas en:\n - {log_path}\n - {json_path}\n - {GRAFICAS_DIR}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
