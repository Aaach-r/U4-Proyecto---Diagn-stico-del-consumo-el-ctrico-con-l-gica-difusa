"""Sistema de inferencia difusa de Sugeno de orden cero para prioridad de verificación.

Entradas:
- Exceso de consumo (%): máximo(0, (P50 - referencia) / referencia * 100)
  Términos lingüísticos: bajo, medio, alto
- Amplitud relativa de la banda (%): (P90 - P10) / referencia * 100
  Términos lingüísticos: estrecha, media, amplia

Salida:
- Prioridad de verificación en [0, 100], clasificada en:
  * Baja:  [0, 35)
  * Media: [35, 70)
  * Alta:  [70, 100]
"""

from __future__ import annotations

from dataclasses import dataclass
import math
from typing import Optional


# Definición de funciones de pertenencia trapezoidales (a, b, c, d)
# Se usan hombros abiertos (-inf en el extremo izquierdo y +inf en el derecho)
# para garantizar cobertura total del dominio [0, +inf), incluidos los extremos.
MFS_EXCESO: dict[str, tuple[float, float, float, float]] = {
    "bajo": (-math.inf, 0.0, 10.0, 30.0),
    "medio": (10.0, 30.0, 50.0, 75.0),
    "alto": (50.0, 75.0, math.inf, math.inf),
}

MFS_AMPLITUD: dict[str, tuple[float, float, float, float]] = {
    "estrecha": (-math.inf, 0.0, 30.0, 55.0),
    "media": (30.0, 55.0, 75.0, 100.0),
    "amplia": (75.0, 100.0, math.inf, math.inf),
}

TERMINOS_EXCESO = ("bajo", "medio", "alto")
TERMINOS_AMPLITUD = ("estrecha", "media", "amplia")

# Matriz de 9 reglas de Sugeno de orden cero: (id, termino_exceso, termino_amplitud, constante_z, justificacion)
REGLAS_SUGENO: list[dict[str, object]] = [
    {
        "id": "R1",
        "exceso": "bajo",
        "amplitud": "estrecha",
        "z": 10.0,
        "descripcion": "SI exceso es bajo Y banda es estrecha ENTONCES prioridad = 10",
        "justificacion": "Consumo esperado alineado con el habitual y alta estabilidad predictiva.",
    },
    {
        "id": "R2",
        "exceso": "bajo",
        "amplitud": "media",
        "z": 20.0,
        "descripcion": "SI exceso es bajo Y banda es media ENTONCES prioridad = 20",
        "justificacion": "Sin exceso central, pero con variabilidad moderada típica del hogar.",
    },
    {
        "id": "R3",
        "exceso": "bajo",
        "amplitud": "amplia",
        "z": 35.0,
        "descripcion": "SI exceso es bajo Y banda es amplia ENTONCES prioridad = 35",
        "justificacion": "Aunque P50 no excede el habitual, una banda amplia advierte riesgo de pico alto (P90).",
    },
    {
        "id": "R4",
        "exceso": "medio",
        "amplitud": "estrecha",
        "z": 45.0,
        "descripcion": "SI exceso es medio Y banda es estrecha ENTONCES prioridad = 45",
        "justificacion": "Exceso moderado con alta certeza; amerita revisión preventiva de hábitos.",
    },
    {
        "id": "R5",
        "exceso": "medio",
        "amplitud": "media",
        "z": 55.0,
        "descripcion": "SI exceso es medio Y banda es media ENTONCES prioridad = 55",
        "justificacion": "Exceso moderado con variabilidad habitual; prioridad intermedia de verificación.",
    },
    {
        "id": "R6",
        "exceso": "medio",
        "amplitud": "amplia",
        "z": 70.0,
        "descripcion": "SI exceso es medio Y banda es amplia ENTONCES prioridad = 70",
        "justificacion": "Exceso moderado combinado con alta incertidumbre que eleva el riesgo de picos altos.",
    },
    {
        "id": "R7",
        "exceso": "alto",
        "amplitud": "estrecha",
        "z": 80.0,
        "descripcion": "SI exceso es alto Y banda es estrecha ENTONCES prioridad = 80",
        "justificacion": "Exceso elevado confirmado con poca incertidumbre; requiere atención prioritaria.",
    },
    {
        "id": "R8",
        "exceso": "alto",
        "amplitud": "media",
        "z": 90.0,
        "descripcion": "SI exceso es alto Y banda es media ENTONCES prioridad = 90",
        "justificacion": "Exceso elevado con banda moderada; alta probabilidad de sobredemanda.",
    },
    {
        "id": "R9",
        "exceso": "alto",
        "amplitud": "amplia",
        "z": 95.0,
        "descripcion": "SI exceso es alto Y banda es amplia ENTONCES prioridad = 95",
        "justificacion": "Escenario crítico: exceso elevado y máxima volatilidad en el pronóstico.",
    },
]

# Cortes de la escala de interpretación de prioridad [0, 100]
UMBRAL_MEDIA = 35.0
UMBRAL_ALTA = 70.0


@dataclass(frozen=True)
class EntradasSugeno:
    """Entradas numéricas del sistema difuso calculadas a partir de P10, P50, P90 y referencia."""

    exceso_pct: float
    amplitud_pct: float


@dataclass(frozen=True)
class TrazaReglaSugeno:
    """Detalle auditable de una regla de Sugeno evaluada."""

    id: str
    termino_exceso: str
    termino_amplitud: str
    mu_exceso: float
    mu_amplitud: float
    fuerza_activacion: float
    constante_z: float
    aporte_ponderado: float
    activa: bool
    descripcion: str


@dataclass(frozen=True)
class ResultadoSugeno:
    """Resultado completo y trazable de la inferencia difusa Sugeno de orden cero."""

    exceso_pct: float
    amplitud_pct: float
    grados_exceso: dict[str, float]
    grados_amplitud: dict[str, float]
    reglas: list[TrazaReglaSugeno]
    reglas_activadas: list[TrazaReglaSugeno]
    suma_fuerzas: float
    suma_ponderada: float
    prioridad: float
    nivel: str
    interpretacion: str


def pertenencia_trapezoidal(x: float, a: float, b: float, c: float, d: float) -> float:
    """Evalúa una función de pertenencia trapezoidal con soporte para hombros abiertos."""
    if x < 0:
        x = 0.0

    # Hombro izquierdo: (-inf, b, c, d)
    if math.isinf(a) and a < 0:
        if x <= c:
            return 1.0
        if x >= d:
            return 0.0
        return (d - x) / (d - c)

    # Hombro derecho: (a, b, +inf, +inf)
    if math.isinf(d) and d > 0:
        if x <= a:
            return 0.0
        if x >= b:
            return 1.0
        return (x - a) / (b - a)

    # Trapecio o triángulo estándar
    if x <= a or x >= d:
        return 0.0
    if b <= x <= c:
        return 1.0
    if a < x < b:
        return (x - a) / (b - a)
    return (d - x) / (d - c)


def calcular_entradas_sugeno(
    p10: float,
    p50: float,
    p90: float,
    referencia: Optional[float],
) -> tuple[Optional[EntradasSugeno], Optional[str]]:
    """Calcula Exceso (%) y Amplitud relativa (%) según la sección 3 del documento.

    Fórmulas:
    - Exceso (%) = máximo(0, (P50 - referencia) / referencia * 100)
    - Amplitud relativa (%) = (P90 - P10) / referencia * 100
    """
    if referencia is None or (isinstance(referencia, float) and math.isnan(referencia)):
        return None, (
            "Falta el consumo habitual de referencia; no es posible calcular el exceso, "
            "la amplitud relativa ni la prioridad de verificación."
        )
    if referencia <= 0:
        return None, (
            "La referencia habitual vale cero o es negativa; la prioridad de verificación "
            "queda sin calcular para evitar división entre cero."
        )
    if p90 < p10:
        return None, "Error de cuantiles: P90 no puede ser menor que P10."

    exceso_pct = max(0.0, (p50 - referencia) / referencia * 100.0)
    amplitud_pct = (p90 - p10) / referencia * 100.0
    return EntradasSugeno(exceso_pct=exceso_pct, amplitud_pct=amplitud_pct), None


def clasificar_prioridad(prioridad: float) -> tuple[str, str]:
    """Interpreta la puntuación [0, 100] en Baja, Media o Alta."""
    if prioridad < UMBRAL_MEDIA:
        return (
            "Baja",
            "Consumo esperado dentro del comportamiento habitual; basta con seguimiento rutinario.",
        )
    if prioridad < UMBRAL_ALTA:
        return (
            "Media",
            "Incremento moderado o incertidumbre relevante; conviene verificar aparatos activos y hábitos de uso.",
        )
    return (
        "Alta",
        "Exceso elevado y/o alta volatilidad predictiva; revisar de inmediato los equipos en uso y aplicar medidas de ahorro.",
    )


def evaluar_sugeno(exceso_pct: float, amplitud_pct: float) -> ResultadoSugeno:
    """Ejecuta la inferencia de Sugeno de orden cero (mínimo + promedio ponderado)."""
    if exceso_pct < 0 or amplitud_pct < 0:
        raise ValueError("El exceso y la amplitud relativa deben ser valores no negativos.")

    grados_exceso = {
        termino: pertenencia_trapezoidal(exceso_pct, *params)
        for termino, params in MFS_EXCESO.items()
    }
    grados_amplitud = {
        termino: pertenencia_trapezoidal(amplitud_pct, *params)
        for termino, params in MFS_AMPLITUD.items()
    }

    trazas: list[TrazaReglaSugeno] = []
    for regla in REGLAS_SUGENO:
        t_exc = str(regla["exceso"])
        t_amp = str(regla["amplitud"])
        z = float(regla["z"])
        mu_e = grados_exceso[t_exc]
        mu_a = grados_amplitud[t_amp]
        w = min(mu_e, mu_a)
        trazas.append(
            TrazaReglaSugeno(
                id=str(regla["id"]),
                termino_exceso=t_exc,
                termino_amplitud=t_amp,
                mu_exceso=mu_e,
                mu_amplitud=mu_a,
                fuerza_activacion=w,
                constante_z=z,
                aporte_ponderado=w * z,
                activa=w > 0.0,
                descripcion=str(regla["descripcion"]),
            )
        )

    activadas = [r for r in trazas if r.activa]
    suma_w = sum(r.fuerza_activacion for r in trazas)
    if suma_w <= 0.0:
        raise RuntimeError(
            "Ninguna regla se activó. Verifique la cobertura de las funciones de pertenencia."
        )

    suma_wz = sum(r.aporte_ponderado for r in trazas)
    prioridad = suma_wz / suma_w
    nivel, interpretacion = clasificar_prioridad(prioridad)

    return ResultadoSugeno(
        exceso_pct=exceso_pct,
        amplitud_pct=amplitud_pct,
        grados_exceso=grados_exceso,
        grados_amplitud=grados_amplitud,
        reglas=trazas,
        reglas_activadas=activadas,
        suma_fuerzas=suma_w,
        suma_ponderada=suma_wz,
        prioridad=prioridad,
        nivel=nivel,
        interpretacion=interpretacion,
    )
