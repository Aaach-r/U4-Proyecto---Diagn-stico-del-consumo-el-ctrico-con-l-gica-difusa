"""Pruebas unitarias e integración del sistema de diagnóstico eléctrico con lógica difusa."""

from __future__ import annotations

import math
import pathlib
import sys

import pandas as pd
import pytest

ROOT_DIR = pathlib.Path(__file__).resolve().parent.parent
if str(ROOT_DIR) not in sys.path:
    sys.path.insert(0, str(ROOT_DIR))

from src.cfe_rules import CATALOGO_REGLAS_CFE, HechosAparatos, evaluar_recomendaciones_cfe
from src.config import CASOS_HISTORICOS, DATASET_CSV
from src.data_loader import cargar_historico, evaluar_corte, resolver_corte_historico
from src.diagnostic import diagnosticar_controlado, obtener_casos_controlados_oficiales
from src.fuzzy_sugeno import (
    MFS_AMPLITUD,
    MFS_EXCESO,
    REGLAS_SUGENO,
    calcular_entradas_sugeno,
    evaluar_sugeno,
    pertenencia_trapezoidal,
)


def test_entradas_sugeno_formulas_y_bordes():
    # C1: P10=56, P50=80, P90=104, Ref=80 -> Exceso 0%, Amplitud 60%
    ent, err = calcular_entradas_sugeno(56, 80, 104, 80)
    assert err is None and ent is not None
    assert math.isclose(ent.exceso_pct, 0.0, abs_tol=1e-9)
    assert math.isclose(ent.amplitud_pct, 60.0, abs_tol=1e-9)

    # P50 por debajo de la referencia debe acotarse a Exceso = 0%
    ent_neg, err_neg = calcular_entradas_sugeno(30, 50, 90, 100)
    assert err_neg is None and ent_neg is not None
    assert ent_neg.exceso_pct == 0.0
    assert math.isclose(ent_neg.amplitud_pct, 60.0, abs_tol=1e-9)

    # C5: referencia faltante o cero
    ent_none, err_none = calcular_entradas_sugeno(96, 120, 144, None)
    assert ent_none is None and err_none is not None
    ent_zero, err_zero = calcular_entradas_sugeno(96, 120, 144, 0.0)
    assert ent_zero is None and err_zero is not None


def test_cobertura_total_y_particion_ruspini():
    assert len(REGLAS_SUGENO) == 9
    for x in [0.0, 5.0, 10.0, 20.0, 30.0, 50.0, 65.0, 75.0, 100.0, 500.0, 1500.0]:
        suma_e = sum(pertenencia_trapezoidal(x, *p) for p in MFS_EXCESO.values())
        assert math.isclose(suma_e, 1.0, abs_tol=1e-9), f"Exceso {x} no suma 1 ({suma_e})"

        suma_a = sum(pertenencia_trapezoidal(x, *p) for p in MFS_AMPLITUD.values())
        assert math.isclose(suma_a, 1.0, abs_tol=1e-9), f"Amplitud {x} no suma 1 ({suma_a})"

        res = evaluar_sugeno(x, x)
        assert len(res.reglas_activadas) >= 1
        assert 0.0 <= res.prioridad <= 100.0


def test_monotonicidad_sugeno():
    # Al aumentar el exceso (banda fija), la prioridad no disminuye
    for amp in [15.0, 60.0, 120.0]:
        prev = -1.0
        for exc in [0.0, 15.0, 30.0, 50.0, 65.0, 80.0, 120.0]:
            p = evaluar_sugeno(exc, amp).prioridad
            assert p >= prev - 1e-9
            prev = p

    # Al ensancharse la banda (exceso fijo), la prioridad no disminuye
    for exc in [0.0, 40.0, 85.0]:
        prev = -1.0
        for amp in [10.0, 40.0, 60.0, 87.5, 110.0, 200.0]:
            p = evaluar_sugeno(exc, amp).prioridad
            assert p >= prev - 1e-9
            prev = p


def test_casos_controlados_c1_a_c6_y_comprobacion_manual():
    casos = {c["id"]: c for c in obtener_casos_controlados_oficiales()}

    # C1: 0% exceso, 60% amplitud -> R2 -> 20.0 (Baja)
    d1 = diagnosticar_controlado(
        caso_id="C1", titulo=casos["C1"]["titulo"],
        p10=casos["C1"]["p10"], p50=casos["C1"]["p50"], p90=casos["C1"]["p90"],
        referencia=casos["C1"]["referencia"], hechos=casos["C1"]["hechos"],
    )
    assert d1.sugeno is not None
    assert math.isclose(d1.sugeno.prioridad, 20.0, abs_tol=1e-6)
    assert d1.sugeno.nivel == "Baja"

    # C2: 50% exceso, 60% amplitud -> R5 -> 55.0 (Media) + CFE-AC-01 aplicable
    d2 = diagnosticar_controlado(
        caso_id="C2", titulo=casos["C2"]["titulo"],
        p10=casos["C2"]["p10"], p50=casos["C2"]["p50"], p90=casos["C2"]["p90"],
        referencia=casos["C2"]["referencia"], hechos=casos["C2"]["hechos"],
    )
    assert d2.sugeno is not None and d2.recomendaciones is not None
    assert math.isclose(d2.sugeno.prioridad, 55.0, abs_tol=1e-6)
    assert d2.sugeno.nivel == "Media"
    assert [r.regla.id for r in d2.recomendaciones.aplicables] == ["CFE-AC-01"]
    assert d2.recomendaciones.aplicables[0].grado_activacion == 1.0
    assert len(d2.recomendaciones.pendientes_confirmacion) == 0

    # C3: 80% exceso, 100% amplitud -> R9 -> 95.0 (Alta) + ordenamiento CFE
    d3 = diagnosticar_controlado(
        caso_id="C3", titulo=casos["C3"]["titulo"],
        p10=casos["C3"]["p10"], p50=casos["C3"]["p50"], p90=casos["C3"]["p90"],
        referencia=casos["C3"]["referencia"], hechos=casos["C3"]["hechos"],
    )
    assert d3.sugeno is not None and d3.recomendaciones is not None
    assert math.isclose(d3.sugeno.prioridad, 95.0, abs_tol=1e-6)
    assert d3.sugeno.nivel == "Alta"
    grados_c3 = [r.grado_activacion for r in d3.recomendaciones.aplicables]
    assert grados_c3 == sorted(grados_c3, reverse=True)

    # C4: mismos números que C2, pero temperatura desconocida -> prioridad igual (55.0), CFE-AC-01 pendiente
    d4 = diagnosticar_controlado(
        caso_id="C4", titulo=casos["C4"]["titulo"],
        p10=casos["C4"]["p10"], p50=casos["C4"]["p50"], p90=casos["C4"]["p90"],
        referencia=casos["C4"]["referencia"], hechos=casos["C4"]["hechos"],
    )
    assert d4.sugeno is not None and d4.recomendaciones is not None
    assert math.isclose(d4.sugeno.prioridad, d2.sugeno.prioridad, abs_tol=1e-9)
    assert len(d4.recomendaciones.aplicables) == 0
    assert [r.regla.id for r in d4.recomendaciones.pendientes_confirmacion] == ["CFE-AC-01"]
    assert "ac_temperatura_c" in d4.recomendaciones.pendientes_confirmacion[0].datos_faltantes

    # C5: sin referencia -> prioridad None, pronóstico presente, hechos evaluados por separado
    d5 = diagnosticar_controlado(
        caso_id="C5", titulo=casos["C5"]["titulo"],
        p10=casos["C5"]["p10"], p50=casos["C5"]["p50"], p90=casos["C5"]["p90"],
        referencia=casos["C5"]["referencia"], hechos=casos["C5"]["hechos"],
    )
    assert d5.sugeno is None
    assert d5.mensaje_error_prioridad is not None
    assert d5.p50 == 120.0
    assert d5.recomendaciones is not None and len(d5.recomendaciones.aplicables) >= 1

    # C6: comprobación manual en traslape (Exceso 65%, Amplitud 87.5%) -> 142.50 / 1.80 = 79.166666...
    d6 = diagnosticar_controlado(
        caso_id="C6", titulo=casos["C6"]["titulo"],
        p10=casos["C6"]["p10"], p50=casos["C6"]["p50"], p90=casos["C6"]["p90"],
        referencia=casos["C6"]["referencia"], hechos=casos["C6"]["hechos"],
    )
    assert d6.sugeno is not None
    assert math.isclose(d6.sugeno.exceso_pct, 65.0, abs_tol=1e-9)
    assert math.isclose(d6.sugeno.amplitud_pct, 87.5, abs_tol=1e-9)
    assert len(d6.sugeno.reglas_activadas) == 4
    assert math.isclose(d6.sugeno.suma_fuerzas, 1.80, abs_tol=1e-9)
    assert math.isclose(d6.sugeno.suma_ponderada, 142.50, abs_tol=1e-9)
    assert math.isclose(d6.sugeno.prioridad, 142.50 / 1.80, abs_tol=1e-9)
    assert d6.sugeno.nivel == "Alta"


def test_reglas_cfe_activacion_gradual_y_desempate():
    assert len(CATALOGO_REGLAS_CFE) >= 4

    # Verificar activación gradual exacta de temperatura de aire acondicionado (24 °C -> 0, 22 °C -> 0.5, 20 °C -> 1.0)
    r24 = evaluar_recomendaciones_cfe(HechosAparatos(ac_encendido="si", ac_temperatura_c=24.0))
    assert all(e.regla.id != "CFE-AC-01" for e in r24.aplicables)

    r22 = evaluar_recomendaciones_cfe(HechosAparatos(ac_encendido="si", ac_temperatura_c=22.0))
    ac22 = next(e for e in r22.aplicables if e.regla.id == "CFE-AC-01")
    assert math.isclose(ac22.grado_activacion, 0.50, abs_tol=1e-9)

    r20 = evaluar_recomendaciones_cfe(HechosAparatos(ac_encendido="si", ac_temperatura_c=20.0))
    ac20 = next(e for e in r20.aplicables if e.regla.id == "CFE-AC-01")
    assert math.isclose(ac20.grado_activacion, 1.00, abs_tol=1e-9)

    # Desempate: mismo grado (0.50) entre CFE-AC-01 (peso 3) y CFE-ELE-01 (peso 1) -> AC primero
    r_empate = evaluar_recomendaciones_cfe(
        HechosAparatos(
            ac_encendido="si",
            ac_temperatura_c=22.0,
            ac_habitacion_ocupada="si",
            ac_habitacion_cerrada="si",
            ac_dias_sin_limpiar_filtro=10,
            luces_encendidas="no",
            electronicos_standby_cantidad=2,
            refri_distancia_pared_cm=15.0,
            refri_comida_caliente="no",
        )
    )
    assert [e.regla.id for e in r_empate.aplicables] == ["CFE-AC-01", "CFE-ELE-01"]


def test_validacion_datos_historicos_y_ajuste_corte():
    if not DATASET_CSV.exists():
        pytest.skip("Dataset histórico aún no descargado.")

    df = cargar_historico(DATASET_CSV)
    assert df["date"].is_monotonic_increasing

    # Los tres cortes oficiales H1–H3 deben cumplir 144 lecturas y 14 días previos
    for cfg in CASOS_HISTORICOS:
        v = resolver_corte_historico(df, cfg["corte_iso"])
        assert v.historial_suficiente
        assert len(v.contexto_valores) == 144
        assert v.referencia_completa_14d
        assert v.consumo_habitual is not None and v.consumo_habitual > 0
        assert v.lectura_real is not None
        assert not v.corte_ajustado

    # Corte al inicio de la serie debe reportar historial insuficiente y referencia incompleta
    v_insuf = evaluar_corte(df, "2016-01-11 20:00:00", estricto_14_dias=True)
    assert not v_insuf.historial_suficiente
    assert not v_insuf.referencia_completa_14d

    # Con resolver_corte_historico debe avanzar automáticamente al siguiente corte válido y registrarlo
    v_adj = resolver_corte_historico(df, "2016-01-11 20:00:00")
    assert v_adj.corte_ajustado
    assert v_adj.motivo_ajuste is not None
    assert v_adj.historial_suficiente and v_adj.referencia_completa_14d
