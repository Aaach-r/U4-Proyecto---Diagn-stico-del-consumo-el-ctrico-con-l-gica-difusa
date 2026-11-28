"""Orquestación integral del diagnóstico eléctrico: pronóstico, Sugeno, CFE y mensajes claros."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Optional

import pandas as pd

from .cfe_rules import (
    HechosAparatos,
    ResultadoRecomendacionesCFE,
    evaluar_recomendaciones_cfe,
)
from .data_loader import VentanaHistorica, resolver_corte_historico
from .forecaster import PronosticadorChronos, PronosticoCuantiles
from .fuzzy_sugeno import ResultadoSugeno, calcular_entradas_sugeno, evaluar_sugeno


@dataclass
class ResultadoDiagnostico:
    """Salida unificada y explicable de un diagnóstico (histórico o controlado)."""

    caso_id: str
    titulo: str
    modo: str  # "historico" o "controlado"
    p10: Optional[float]
    p50: Optional[float]
    p90: Optional[float]
    referencia: Optional[float]
    ventana: Optional[VentanaHistorica] = None
    pronostico: Optional[PronosticoCuantiles] = None
    sugeno: Optional[ResultadoSugeno] = None
    mensaje_error_prioridad: Optional[str] = None
    recomendaciones: Optional[ResultadoRecomendacionesCFE] = None

    # Métricas de comparación posterior (solo modo histórico)
    lectura_real: Optional[float] = None
    ultima_lectura: Optional[float] = None
    error_absoluto_chronos: Optional[float] = None
    error_absoluto_ultima_lectura: Optional[float] = None

    resumen_texto: str = ""


def _construir_resumen_claro(diag: ResultadoDiagnostico) -> str:
    """Redacta un mensaje claro explicando consumo esperado, comparación, reglas y recomendaciones."""
    lineas: list[str] = []
    lineas.append(f"=== Diagnóstico: {diag.titulo} ({diag.caso_id}) ===")

    if diag.ventana is not None:
        if diag.ventana.corte_ajustado and diag.ventana.motivo_ajuste:
            lineas.append(f"[Aviso de corte] {diag.ventana.motivo_ajuste}")
        if not diag.ventana.historial_suficiente:
            lineas.append(f"[Historial insuficiente] {diag.ventana.mensaje_historial}")
        else:
            lineas.append(
                f"Corte evaluado: {diag.ventana.corte_utilizado.strftime('%d/%m/%Y %H:%M')} -> "
                f"Intervalo pronosticado: {diag.ventana.objetivo.strftime('%d/%m/%Y %H:%M')}."
            )

    if diag.p10 is not None and diag.p50 is not None and diag.p90 is not None:
        lineas.append(
            f"Pronóstico agregado (próximos 10 min): central P50 = {diag.p50:.2f} Wh "
            f"(banda predictiva P10–P90: {diag.p10:.2f} – {diag.p90:.2f} Wh)."
        )

    if diag.referencia is not None and diag.referencia > 0:
        diff = (diag.p50 - diag.referencia) if diag.p50 is not None else 0.0
        signo = "+" if diff >= 0 else ""
        lineas.append(
            f"Comparación con consumo habitual: referencia = {diag.referencia:.2f} Wh "
            f"(diferencia P50 − referencia = {signo}{diff:.2f} Wh)."
        )
    else:
        lineas.append("Comparación con consumo habitual: referencia no disponible o igual a cero.")

    if diag.sugeno is not None:
        s = diag.sugeno
        reglas_str = ", ".join(
            f"{r.id} (w={r.fuerza_activacion:.4f}, z={r.constante_z:.0f})"
            for r in s.reglas_activadas
        )
        lineas.append(
            f"Entradas difusas: Exceso = {s.exceso_pct:.2f}%, Amplitud relativa = {s.amplitud_pct:.2f}%."
        )
        lineas.append(
            f"Prioridad de verificación (Sugeno): {s.prioridad:.2f}/100 -> Nivel {s.nivel.upper()}."
        )
        lineas.append(f"Interpretación: {s.interpretacion}")
        lineas.append(f"Reglas Sugeno activadas: {reglas_str}.")
    elif diag.mensaje_error_prioridad:
        lineas.append(f"Prioridad de verificación: SIN CALCULAR. {diag.mensaje_error_prioridad}")

    if diag.lectura_real is not None and diag.error_absoluto_chronos is not None:
        lineas.append(
            f"Evaluación posterior frente a lectura real ({diag.lectura_real:.2f} Wh): "
            f"|P50 − real| = {diag.error_absoluto_chronos:.2f} Wh | "
            f"Última lectura ({diag.ultima_lectura:.2f} Wh): |última − real| = {diag.error_absoluto_ultima_lectura:.2f} Wh."
        )

    if diag.recomendaciones is not None:
        recs = diag.recomendaciones
        if recs.aplicables:
            lineas.append("Acciones de ahorro sugeridas (respaldadas por la CFE):")
            for item in recs.aplicables:
                lineas.append(
                    f"  - [{item.regla.id} | μ={item.grado_activacion:.2f}] {item.regla.accion} "
                    f"(Motivo: {item.detalle} | Fuente: {item.regla.fuente_documento}, {item.regla.fuente_pagina_seccion})."
                )
        else:
            lineas.append("Acciones de ahorro CFE aplicables: ninguna activada con los hechos confirmados.")

        if recs.pendientes_confirmacion:
            lineas.append("Confirmaciones pendientes por datos desconocidos:")
            for item in recs.pendientes_confirmacion:
                lineas.append(f"  - [{item.regla.id}] {item.accion_confirmacion}")

        lineas.append(f"Nota metodológica: {recs.nota_submedicion}")

    return "\n".join(lineas)


def diagnosticar_controlado(
    *,
    caso_id: str,
    titulo: str,
    p10: float,
    p50: float,
    p90: float,
    referencia: Optional[float],
    hechos: Optional[HechosAparatos] = None,
) -> ResultadoDiagnostico:
    """Evalúa un escenario controlado con valores directos de P10, P50, P90 y referencia."""
    entradas, err = calcular_entradas_sugeno(p10, p50, p90, referencia)
    sugeno = evaluar_sugeno(entradas.exceso_pct, entradas.amplitud_pct) if entradas else None
    recomendaciones = evaluar_recomendaciones_cfe(hechos) if hechos is not None else None

    diag = ResultadoDiagnostico(
        caso_id=caso_id,
        titulo=titulo,
        modo="controlado",
        p10=p10,
        p50=p50,
        p90=p90,
        referencia=referencia,
        sugeno=sugeno,
        mensaje_error_prioridad=err,
        recomendaciones=recomendaciones,
    )
    diag.resumen_texto = _construir_resumen_claro(diag)
    return diag


def diagnosticar_corte_historico(
    *,
    df: pd.DataFrame,
    pronosticador: PronosticadorChronos,
    caso_id: str,
    titulo: str,
    corte_solicitado: pd.Timestamp | str,
    hechos: Optional[HechosAparatos] = None,
    permitir_ajuste_corte: bool = True,
) -> ResultadoDiagnostico:
    """Ejecuta el flujo completo de las secciones 2–5 sobre un corte histórico del dataset."""
    if permitir_ajuste_corte:
        ventana = resolver_corte_historico(df, corte_solicitado, requerir_lectura_real=True)
    else:
        from .data_loader import evaluar_corte

        ventana = evaluar_corte(df, corte_solicitado, estricto_14_dias=True)

    recomendaciones = evaluar_recomendaciones_cfe(hechos) if hechos is not None else None

    if not ventana.historial_suficiente:
        diag = ResultadoDiagnostico(
            caso_id=caso_id,
            titulo=titulo,
            modo="historico",
            p10=None,
            p50=None,
            p90=None,
            referencia=ventana.consumo_habitual,
            ventana=ventana,
            mensaje_error_prioridad=ventana.mensaje_historial,
            recomendaciones=recomendaciones,
        )
        diag.resumen_texto = _construir_resumen_claro(diag)
        return diag

    # 1. Pronóstico con Chronos-Bolt Tiny (usando únicamente las 144 lecturas hasta el corte)
    pronostico = pronosticador.predecir_siguiente_intervalo(ventana.contexto_valores)

    # 2. Entradas difusas y prioridad Sugeno (antes de revelar la lectura real)
    referencia_valida = ventana.consumo_habitual if ventana.referencia_disponible else None
    entradas, err = calcular_entradas_sugeno(
        pronostico.p10, pronostico.p50, pronostico.p90, referencia_valida
    )
    if err is not None and not ventana.referencia_disponible:
        err = f"{ventana.mensaje_referencia} {err}"
    sugeno = evaluar_sugeno(entradas.exceso_pct, entradas.amplitud_pct) if entradas else None

    # 3. Evaluación posterior frente a la lectura real reservada y baseline ingenuo
    err_chronos = None
    err_ultima = None
    if ventana.lectura_real is not None:
        err_chronos = abs(pronostico.p50 - ventana.lectura_real)
        if ventana.ultima_lectura is not None:
            err_ultima = abs(ventana.ultima_lectura - ventana.lectura_real)

    diag = ResultadoDiagnostico(
        caso_id=caso_id,
        titulo=titulo,
        modo="historico",
        p10=pronostico.p10,
        p50=pronostico.p50,
        p90=pronostico.p90,
        referencia=referencia_valida,
        ventana=ventana,
        pronostico=pronostico,
        sugeno=sugeno,
        mensaje_error_prioridad=err,
        recomendaciones=recomendaciones,
        lectura_real=ventana.lectura_real,
        ultima_lectura=ventana.ultima_lectura,
        error_absoluto_chronos=err_chronos,
        error_absoluto_ultima_lectura=err_ultima,
    )
    diag.resumen_texto = _construir_resumen_claro(diag)
    return diag


def obtener_casos_controlados_oficiales() -> list[dict]:
    """Devuelve los escenarios controlados C1–C5 (Sección 6.2) más el caso C6 en zona de traslape."""
    hechos_sin_incidencias = HechosAparatos(
        ac_encendido="no",
        luces_encendidas="no",
        electronicos_standby_cantidad=0,
        refri_distancia_pared_cm=12.0,
        refri_comida_caliente="no",
    )

    # C2: hechos completos que activan CFE-AC-01 (aire encendido a 19 °C < 20 °C -> μ = 1.0)
    hechos_c2 = HechosAparatos(
        ac_encendido="si",
        ac_temperatura_c=19.0,
        ac_habitacion_ocupada="si",
        ac_habitacion_cerrada="si",
        ac_dias_sin_limpiar_filtro=10,
        luces_encendidas="no",
        electronicos_standby_cantidad=0,
        refri_distancia_pared_cm=12.0,
        refri_comida_caliente="no",
    )

    # C3: exceso alto y banda amplia, con múltiples condiciones CFE observables para demostrar ordenamiento
    hechos_c3 = HechosAparatos(
        ac_encendido="si",
        ac_temperatura_c=21.0,  # Activación gradual μ = 0.75
        ac_habitacion_ocupada="si",
        ac_habitacion_cerrada="no",  # Activación μ = 0.85
        ac_dias_sin_limpiar_filtro=24,  # Activación gradual μ = 0.60
        luces_encendidas="si",
        espacio_ocupado="no",  # Activación μ = 1.00
        luz_natural_suficiente="si",
        electronicos_standby_cantidad=3,  # Activación gradual μ = 0.75
        refri_distancia_pared_cm=12.0,
        refri_comida_caliente="no",
    )

    # C4: repetir C2 retirando un hecho necesario (temperatura -> desconocido)
    hechos_c4 = HechosAparatos(
        ac_encendido="si",
        ac_temperatura_c=None,  # Dato retirado / desconocido
        ac_habitacion_ocupada="si",
        ac_habitacion_cerrada="si",
        ac_dias_sin_limpiar_filtro=10,
        luces_encendidas="no",
        electronicos_standby_cantidad=0,
        refri_distancia_pared_cm=12.0,
        refri_comida_caliente="no",
    )

    # C5: sin referencia, pero demostrando evaluación independiente de hechos sobre aparatos
    hechos_c5 = HechosAparatos(
        ac_encendido="no",
        luces_encendidas="si",
        espacio_ocupado="no",
        luz_natural_suficiente="si",
        electronicos_standby_cantidad=2,
        refri_distancia_pared_cm=12.0,
        refri_comida_caliente="no",
    )

    # C6: caso en zona de traslape para comprobación manual (Exceso = 65%, Amplitud = 87.5%)
    hechos_c6 = HechosAparatos(
        ac_encendido="si",
        ac_temperatura_c=22.0,  # Activación gradual exacta μ = 0.50
        ac_habitacion_ocupada="si",
        ac_habitacion_cerrada="si",
        ac_dias_sin_limpiar_filtro=12,
        luces_encendidas="no",
        electronicos_standby_cantidad=2,  # Activación gradual exacta μ = 0.50
        refri_distancia_pared_cm=12.0,
        refri_comida_caliente="no",
    )

    return [
        {
            "id": "C1",
            "titulo": "C1 · Consumo habitual",
            "p10": 56.0,
            "p50": 80.0,
            "p90": 104.0,
            "referencia": 80.0,
            "esperado_resumen": "Exceso 0 %, amplitud 60 % -> R2 (w=1.0, z=20) -> Prioridad 20.00 (Baja).",
            "hechos": hechos_sin_incidencias,
        },
        {
            "id": "C2",
            "titulo": "C2 · Exceso",
            "p10": 96.0,
            "p50": 120.0,
            "p90": 144.0,
            "referencia": 80.0,
            "esperado_resumen": (
                "Exceso 50 %, amplitud 60 % -> R5 (w=1.0, z=55) -> Prioridad 55.00 (Media); "
                "activa CFE-AC-01 (μ=1.00, aire a 19 °C)."
            ),
            "hechos": hechos_c2,
        },
        {
            "id": "C3",
            "titulo": "C3 · Exceso y banda amplia",
            "p10": 96.0,
            "p50": 144.0,
            "p90": 176.0,
            "referencia": 80.0,
            "esperado_resumen": (
                "Exceso 80 %, amplitud 100 % -> R9 (w=1.0, z=95) -> Prioridad 95.00 (Alta); "
                "múltiples reglas CFE ordenadas por μ y peso."
            ),
            "hechos": hechos_c3,
        },
        {
            "id": "C4",
            "titulo": "C4 · Dato desconocido",
            "p10": 96.0,
            "p50": 120.0,
            "p90": 144.0,
            "referencia": 80.0,
            "esperado_resumen": (
                "Misma prioridad que C2 (55.00, Media), pero CFE-AC-01 pasa a pendiente "
                "de confirmación al desconocerse la temperatura del aire acondicionado."
            ),
            "hechos": hechos_c4,
        },
        {
            "id": "C5",
            "titulo": "C5 · Sin referencia",
            "p10": 96.0,
            "p50": 120.0,
            "p90": 144.0,
            "referencia": None,
            "esperado_resumen": (
                "Muestra pronóstico (96 / 120 / 144 Wh), indica falta de referencia para calcular "
                "la prioridad y evalúa hechos de aparatos por separado."
            ),
            "hechos": hechos_c5,
        },
        {
            "id": "C6",
            "titulo": "C6 · Traslape (comprobación manual)",
            "p10": 90.0,
            "p50": 132.0,
            "p90": 160.0,
            "referencia": 80.0,
            "esperado_resumen": (
                "Exceso 65.0 % (medio=0.40, alto=0.60) y amplitud 87.5 % (media=0.50, amplia=0.50) -> "
                "4 reglas activas (R5, R6, R8, R9) -> 142.50 / 1.80 = 79.17 (Alta)."
            ),
            "hechos": hechos_c6,
        },
    ]
