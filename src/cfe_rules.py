"""Reglas de recomendación de ahorro energético fundamentadas en publicaciones oficiales de la CFE.

Fuentes consultadas:
1. Comisión Federal de Electricidad (CFE), "Somos más que ahorro. Guía de consumo responsable", 2024.
   https://app.cfe.mx/Libros/LIBRO_Somos_mas_que_ahorro.pdf
2. Comisión Federal de Electricidad (CFE), "¡Y se hizo la luz!", 2023.
   https://app.cfe.mx/Libros/LIBRO_se_hizo_la_luz.pdf

Todas las reglas se evalúan a partir de hechos observables reportados por el usuario,
de manera independiente al consumo eléctrico agregado (Wh). Incluye manejo explícito
de respuestas desconocidas, reglas con activación gradual y criterio documentado de ordenamiento.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Literal, Optional

from .config import URL_CFE_LUZ, URL_CFE_SOMOS

RespuestaBinaria = Literal["si", "no", "desconocido"]


NOTA_SUBMEDICION = (
    "Importante: los hechos reportados sobre aparatos y hábitos se evalúan por separado "
    "para orientar acciones preventivas de ahorro. Debido a que el histórico 'Appliances' "
    "registra energía eléctrica agregada del hogar, se requieren mediciones individuales "
    "por equipo (submedición) para atribuir una parte específica del consumo agregado a "
    "un aparato particular."
)

CRITERIO_ORDENAMIENTO = (
    "Las recomendaciones aplicables se ordenan por: "
    "(1) grado de activación descendente (mayor urgencia/desviación primero), "
    "(2) peso de impacto energético típico del equipo (Aire acondicionado = 3, "
    "Refrigerador e Iluminación = 2, Aparatos electrónicos en espera = 1), y "
    "(3) identificador alfabético de la regla para garantizar reproducibilidad."
)


@dataclass
class HechosAparatos:
    """Hechos observables reportados por el usuario sobre el estado y hábitos de aparatos.

    Cualquier campo en None o 'desconocido' representa información faltante que el sistema
    maneja explícitamente solicitando confirmación cuando impide evaluar una regla.
    """

    # Aire acondicionado
    ac_encendido: RespuestaBinaria = "desconocido"
    ac_temperatura_c: Optional[float] = None
    ac_habitacion_ocupada: RespuestaBinaria = "desconocido"
    ac_habitacion_cerrada: RespuestaBinaria = "desconocido"
    ac_dias_sin_limpiar_filtro: Optional[int] = None

    # Iluminación
    luces_encendidas: RespuestaBinaria = "desconocido"
    espacio_ocupado: RespuestaBinaria = "desconocido"
    luz_natural_suficiente: RespuestaBinaria = "desconocido"

    # Aparatos electrónicos / consumo fantasma
    electronicos_standby_cantidad: Optional[int] = None

    # Refrigerador
    refri_distancia_pared_cm: Optional[float] = None
    refri_comida_caliente: RespuestaBinaria = "desconocido"


@dataclass(frozen=True)
class DefinicionReglaCFE:
    """Registro estructurado de cada regla derivada de documentos de la CFE (Sección 5)."""

    id: str
    equipo_habito: str
    tipo_activacion: str
    entradas_requeridas: list[str]
    antecedente: str
    accion: str
    fuente_documento: str
    fuente_pagina_seccion: str
    fuente_url: str
    umbrales_documento: str
    umbrales_equipo: str
    peso_impacto: int


CATALOGO_REGLAS_CFE: list[DefinicionReglaCFE] = [
    DefinicionReglaCFE(
        id="CFE-AC-01",
        equipo_habito="Aire acondicionado (ajuste de temperatura)",
        tipo_activacion="Gradual (difusa)",
        entradas_requeridas=["ac_encendido", "ac_temperatura_c"],
        antecedente=(
            "ac_encendido == 'si' Y ac_temperatura_c < 24 °C "
            "(activación lineal de 0.0 en 24 °C hasta 1.0 en <= 20 °C)"
        ),
        accion=(
            "Ajustar el termostato del aire acondicionado al rango óptimo de 24 a 26 °C "
            "y evitar configurarlo por debajo de 20 °C para no sobrecargar el compresor."
        ),
        fuente_documento="Somos más que ahorro. Guía de consumo responsable (CFE, 2024)",
        fuente_pagina_seccion="Sección 'Consideraciones para aires acondicionados', p. impresa 60 (PDF p. 62)",
        fuente_url=URL_CFE_SOMOS,
        umbrales_documento="Rango óptimo 24–26 °C; por debajo de 20 °C aumenta el trabajo del compresor y el consumo.",
        umbrales_equipo="Interpolación gradual lineal entre 24 °C (μ = 0) y 20 °C (μ = 1).",
        peso_impacto=3,
    ),
    DefinicionReglaCFE(
        id="CFE-AC-02",
        equipo_habito="Aire acondicionado (ocupación y aislamiento de la habitación)",
        tipo_activacion="Discreta con severidad diferenciada",
        entradas_requeridas=["ac_encendido", "ac_habitacion_ocupada", "ac_habitacion_cerrada"],
        antecedente=(
            "ac_encendido == 'si' Y (ac_habitacion_ocupada == 'no' O ac_habitacion_cerrada == 'no')"
        ),
        accion=(
            "Apagar el aire acondicionado al salir del espacio y mantener puertas y ventanas "
            "completamente cerradas para aislar la habitación mientras esté encendido."
        ),
        fuente_documento="Somos más que ahorro (CFE, 2024) y ¡Y se hizo la luz! (CFE, 2023)",
        fuente_pagina_seccion=(
            "Somos más que ahorro, 'Consideraciones para aires acondicionados', p. impresa 61 (PDF p. 63); "
            "¡Y se hizo la luz!, Cap. 18 'Aire acondicionado y calefacción', p. impresa 111 (PDF p. 61)"
        ),
        fuente_url=URL_CFE_SOMOS,
        umbrales_documento="Condiciones observables directas: salir del espacio / mantener la habitación cerrada y aislada.",
        umbrales_equipo="Grado 1.0 si la habitación está desocupada y 0.85 si está ocupada pero sin aislar.",
        peso_impacto=3,
    ),
    DefinicionReglaCFE(
        id="CFE-AC-03",
        equipo_habito="Aire acondicionado (limpieza periódica del filtro)",
        tipo_activacion="Gradual (difusa)",
        entradas_requeridas=["ac_encendido", "ac_dias_sin_limpiar_filtro"],
        antecedente=(
            "ac_encendido == 'si' Y ac_dias_sin_limpiar_filtro > 15 días "
            "(activación lineal de 0.0 en 15 días hasta 1.0 en >= 30 días)"
        ),
        accion=(
            "Retirar polvo y moho y limpiar el filtro del aire acondicionado cada 15 días "
            "para evitar que el compresor trabaje sobrecargado y consuma más energía."
        ),
        fuente_documento="Somos más que ahorro. Guía de consumo responsable (CFE, 2024)",
        fuente_pagina_seccion="Sección 'Consideraciones para aires acondicionados', p. impresa 61 (PDF p. 63)",
        fuente_url=URL_CFE_SOMOS,
        umbrales_documento="Frecuencia de limpieza recomendada de cada 15 días.",
        umbrales_equipo="Saturación gradual lineal hasta μ = 1.0 al alcanzar el doble del periodo (30 días).",
        peso_impacto=3,
    ),
    DefinicionReglaCFE(
        id="CFE-ILU-01",
        equipo_habito="Iluminación interior (espacios vacíos y luz natural)",
        tipo_activacion="Discreta con severidad diferenciada",
        entradas_requeridas=["luces_encendidas", "espacio_ocupado", "luz_natural_suficiente"],
        antecedente=(
            "luces_encendidas == 'si' Y (espacio_ocupado == 'no' O luz_natural_suficiente == 'si')"
        ),
        accion=(
            "Apagar las luces en habitaciones vacías y abrir cortinas para aprovechar al máximo "
            "la luz natural cuando sea suficiente."
        ),
        fuente_documento="Somos más que ahorro (CFE, 2024) y ¡Y se hizo la luz! (CFE, 2023)",
        fuente_pagina_seccion=(
            "Somos más que ahorro, 'Iluminar y ahorrar es posible', p. impresa 62 (PDF p. 64); "
            "¡Y se hizo la luz!, Cap. 18 'Tips para ahorrar energía de forma cotidiana', p. impresa 110 (PDF p. 61)"
        ),
        fuente_url=URL_CFE_SOMOS,
        umbrales_documento="Condiciones observables directas: apagar luces al salir de una habitación vacía y aprovechar luz natural.",
        umbrales_equipo="Grado 1.0 por habitación vacía con luces encendidas y 0.80 por luz artificial innecesaria con luz natural suficiente.",
        peso_impacto=2,
    ),
    DefinicionReglaCFE(
        id="CFE-ELE-01",
        equipo_habito="Aparatos electrónicos y cargadores sin uso (consumo fantasma)",
        tipo_activacion="Gradual (difusa)",
        entradas_requeridas=["electronicos_standby_cantidad"],
        antecedente=(
            "electronicos_standby_cantidad >= 1 "
            "(activación gradual μ = min(1.0, cantidad / 4))"
        ),
        accion=(
            "Apagar y desconectar los aparatos electrónicos, cargadores de celular y reguladores "
            "de voltaje que no estén en uso (o usar un multicontacto sin saturarlo) para eliminar "
            "el consumo fantasma o 'vampiro'."
        ),
        fuente_documento="Somos más que ahorro (CFE, 2024) y ¡Y se hizo la luz! (CFE, 2023)",
        fuente_pagina_seccion=(
            "Somos más que ahorro, 'Conservación/Ahorro... en aparatos electrónicos', p. impresa 58 (PDF p. 60) "
            "y 'Cargador de celular', p. impresa 67 (PDF p. 69); ¡Y se hizo la luz!, Cap. 18, pp. impresas 110–111 (PDF p. 61)"
        ),
        fuente_url=URL_CFE_LUZ,
        umbrales_documento=(
            "Desconectar todo aparato electrónico o cargador sin uso (los cargadores conectados "
            "consumen entre 5% y 10% de su potencia)."
        ),
        umbrales_equipo="Activación gradual lineal según número de equipos/cargadores conectados sin uso, saturando en 4 o más (μ = 1.0).",
        peso_impacto=1,
    ),
    DefinicionReglaCFE(
        id="CFE-REF-01",
        equipo_habito="Refrigerador (ventilación trasera y temperatura de alimentos)",
        tipo_activacion="Gradual / mixta",
        entradas_requeridas=["refri_distancia_pared_cm", "refri_comida_caliente"],
        antecedente=(
            "refri_distancia_pared_cm < 10 cm O refri_comida_caliente == 'si' "
            "(activación gradual de 0.0 en 10 cm a 1.0 en <= 5 cm; 1.0 si hay comida caliente)"
        ),
        accion=(
            "Separar el refrigerador al menos 10 cm de la pared y lejos de fuentes de calor, "
            "y dejar enfriar los alimentos antes de guardarlos en su interior."
        ),
        fuente_documento="¡Y se hizo la luz! (CFE, 2023)",
        fuente_pagina_seccion="Capítulo 18 'Tips para ahorrar energía de forma cotidiana — Refrigerador', p. impresa 111 (PDF p. 61)",
        fuente_url=URL_CFE_LUZ,
        umbrales_documento="Separación mínima de 10 cm de la pared y prohibición de introducir comida caliente.",
        umbrales_equipo="Rampa gradual lineal entre 10 cm (μ = 0) y 5 cm (μ = 1) cuando la separación es insuficiente.",
        peso_impacto=2,
    ),
]

_MAPA_CATALOGO = {r.id: r for r in CATALOGO_REGLAS_CFE}


@dataclass(frozen=True)
class EvaluacionReglaCFE:
    """Resultado individual al evaluar una regla CFE frente a los hechos disponibles."""

    regla: DefinicionReglaCFE
    estado: Literal["aplicable", "pendiente_confirmacion", "no_aplicable"]
    grado_activacion: float
    detalle: str
    datos_faltantes: list[str]
    accion_confirmacion: Optional[str] = None


@dataclass(frozen=True)
class ResultadoRecomendacionesCFE:
    """Conjunto clasificado y ordenado de recomendaciones CFE evaluadas."""

    aplicables: list[EvaluacionReglaCFE]
    pendientes_confirmacion: list[EvaluacionReglaCFE]
    no_aplicables: list[EvaluacionReglaCFE]
    criterio_ordenamiento: str = CRITERIO_ORDENAMIENTO
    nota_submedicion: str = NOTA_SUBMEDICION


def _eval_ac_01(h: HechosAparatos) -> EvaluacionReglaCFE:
    regla = _MAPA_CATALOGO["CFE-AC-01"]
    if h.ac_encendido == "no":
        return EvaluacionReglaCFE(
            regla=regla,
            estado="no_aplicable",
            grado_activacion=0.0,
            detalle="El aire acondicionado está apagado; no aplica ajuste de temperatura.",
            datos_faltantes=[],
        )
    if h.ac_encendido == "desconocido":
        return EvaluacionReglaCFE(
            regla=regla,
            estado="pendiente_confirmacion",
            grado_activacion=0.0,
            detalle="No se conoce si el aire acondicionado está encendido.",
            datos_faltantes=["ac_encendido", "ac_temperatura_c"],
            accion_confirmacion=(
                "Confirmar si el aire acondicionado está encendido y, en caso afirmativo, "
                "reportar la temperatura configurada en °C."
            ),
        )
    if h.ac_temperatura_c is None:
        return EvaluacionReglaCFE(
            regla=regla,
            estado="pendiente_confirmacion",
            grado_activacion=0.0,
            detalle="El aire acondicionado está encendido, pero se desconoce la temperatura configurada.",
            datos_faltantes=["ac_temperatura_c"],
            accion_confirmacion=(
                "Confirmar la temperatura ajustada en el termostato del aire acondicionado (°C) "
                "para verificar si está por debajo del rango óptimo de 24–26 °C."
            ),
        )

    temp = float(h.ac_temperatura_c)
    if temp >= 24.0:
        return EvaluacionReglaCFE(
            regla=regla,
            estado="no_aplicable",
            grado_activacion=0.0,
            detalle=f"Temperatura configurada en {temp:.1f} °C (dentro o por encima del óptimo 24–26 °C).",
            datos_faltantes=[],
        )
    if temp <= 20.0:
        grado = 1.0
    else:
        grado = (24.0 - temp) / (24.0 - 20.0)

    return EvaluacionReglaCFE(
        regla=regla,
        estado="aplicable",
        grado_activacion=round(grado, 4),
        detalle=(
            f"Aire acondicionado encendido a {temp:.1f} °C (por debajo de 24 °C; "
            f"activación gradual μ = {grado:.2f})."
        ),
        datos_faltantes=[],
    )


def _eval_ac_02(h: HechosAparatos) -> EvaluacionReglaCFE:
    regla = _MAPA_CATALOGO["CFE-AC-02"]
    if h.ac_encendido == "no":
        return EvaluacionReglaCFE(
            regla=regla,
            estado="no_aplicable",
            grado_activacion=0.0,
            detalle="El aire acondicionado está apagado.",
            datos_faltantes=[],
        )
    if h.ac_encendido == "desconocido":
        return EvaluacionReglaCFE(
            regla=regla,
            estado="pendiente_confirmacion",
            grado_activacion=0.0,
            detalle="No se conoce si el aire acondicionado está encendido.",
            datos_faltantes=["ac_encendido"],
            accion_confirmacion=(
                "Confirmar si el aire acondicionado está encendido, si la habitación está ocupada "
                "y si puertas y ventanas están cerradas."
            ),
        )

    # Evaluación segura en disyunción: si ya sabemos que está desocupada o sin aislar, activamos.
    razones = []
    grado = 0.0
    if h.ac_habitacion_ocupada == "no":
        grado = max(grado, 1.0)
        razones.append("la habitación está desocupada")
    if h.ac_habitacion_cerrada == "no":
        grado = max(grado, 0.85)
        razones.append("puertas o ventanas no están cerradas/aisladas")

    if grado > 0.0:
        faltantes = []
        nota_extra = None
        if h.ac_habitacion_ocupada == "desconocido":
            faltantes.append("ac_habitacion_ocupada")
            nota_extra = "También conviene confirmar si hay personas en la habitación."
        elif h.ac_habitacion_cerrada == "desconocido":
            faltantes.append("ac_habitacion_cerrada")
            nota_extra = "También conviene confirmar si puertas y ventanas permanecen cerradas."
        return EvaluacionReglaCFE(
            regla=regla,
            estado="aplicable",
            grado_activacion=grado,
            detalle=f"Aire acondicionado encendido mientras {' y '.join(razones)} (μ = {grado:.2f}).",
            datos_faltantes=faltantes,
            accion_confirmacion=nota_extra,
        )

    faltantes = []
    preguntas = []
    if h.ac_habitacion_ocupada == "desconocido":
        faltantes.append("ac_habitacion_ocupada")
        preguntas.append("si hay personas en la habitación")
    if h.ac_habitacion_cerrada == "desconocido":
        faltantes.append("ac_habitacion_cerrada")
        preguntas.append("si puertas y ventanas están cerradas")

    if faltantes:
        return EvaluacionReglaCFE(
            regla=regla,
            estado="pendiente_confirmacion",
            grado_activacion=0.0,
            detalle="Faltan datos de ocupación o aislamiento con el aire acondicionado encendido.",
            datos_faltantes=faltantes,
            accion_confirmacion=f"Confirmar {' y '.join(preguntas)} mientras el aire acondicionado está encendido.",
        )

    return EvaluacionReglaCFE(
        regla=regla,
        estado="no_aplicable",
        grado_activacion=0.0,
        detalle="Habitación ocupada y correctamente cerrada/aislada.",
        datos_faltantes=[],
    )


def _eval_ac_03(h: HechosAparatos) -> EvaluacionReglaCFE:
    regla = _MAPA_CATALOGO["CFE-AC-03"]
    if h.ac_encendido == "no":
        return EvaluacionReglaCFE(
            regla=regla,
            estado="no_aplicable",
            grado_activacion=0.0,
            detalle="El aire acondicionado está apagado.",
            datos_faltantes=[],
        )
    if h.ac_encendido == "desconocido":
        return EvaluacionReglaCFE(
            regla=regla,
            estado="pendiente_confirmacion",
            grado_activacion=0.0,
            detalle="No se conoce si el aire acondicionado está en uso.",
            datos_faltantes=["ac_encendido", "ac_dias_sin_limpiar_filtro"],
            accion_confirmacion=(
                "Confirmar si el aire acondicionado está encendido y cuántos días han pasado "
                "desde la última limpieza del filtro."
            ),
        )
    if h.ac_dias_sin_limpiar_filtro is None:
        return EvaluacionReglaCFE(
            regla=regla,
            estado="pendiente_confirmacion",
            grado_activacion=0.0,
            detalle="Se desconoce cuándo se limpió por última vez el filtro del aire acondicionado.",
            datos_faltantes=["ac_dias_sin_limpiar_filtro"],
            accion_confirmacion=(
                "Confirmar cuántos días han transcurrido desde la última limpieza del filtro "
                "(la CFE recomienda limpiarlo cada 15 días)."
            ),
        )

    dias = int(h.ac_dias_sin_limpiar_filtro)
    if dias <= 15:
        return EvaluacionReglaCFE(
            regla=regla,
            estado="no_aplicable",
            grado_activacion=0.0,
            detalle=f"Filtro limpiado hace {dias} días (dentro del intervalo de 15 días recomendado por CFE).",
            datos_faltantes=[],
        )
    grado = min(1.0, (dias - 15.0) / 15.0)
    return EvaluacionReglaCFE(
        regla=regla,
        estado="aplicable",
        grado_activacion=round(grado, 4),
        detalle=(
            f"Han pasado {dias} días sin limpiar el filtro del aire acondicionado "
            f"(excede los 15 días recomendados; activación gradual μ = {grado:.2f})."
        ),
        datos_faltantes=[],
    )


def _eval_ilu_01(h: HechosAparatos) -> EvaluacionReglaCFE:
    regla = _MAPA_CATALOGO["CFE-ILU-01"]
    if h.luces_encendidas == "no":
        return EvaluacionReglaCFE(
            regla=regla,
            estado="no_aplicable",
            grado_activacion=0.0,
            detalle="Las luces están apagadas.",
            datos_faltantes=[],
        )
    if h.luces_encendidas == "desconocido":
        return EvaluacionReglaCFE(
            regla=regla,
            estado="pendiente_confirmacion",
            grado_activacion=0.0,
            detalle="Se desconoce si hay luces encendidas.",
            datos_faltantes=["luces_encendidas"],
            accion_confirmacion=(
                "Confirmar si hay luces encendidas, si el espacio está ocupado y si existe "
                "suficiente luz natural."
            ),
        )

    razones = []
    grado = 0.0
    if h.espacio_ocupado == "no":
        grado = max(grado, 1.0)
        razones.append("la habitación está vacía")
    if h.luz_natural_suficiente == "si":
        grado = max(grado, 0.80)
        razones.append("existe luz natural suficiente")

    if grado > 0.0:
        return EvaluacionReglaCFE(
            regla=regla,
            estado="aplicable",
            grado_activacion=grado,
            detalle=f"Luces encendidas cuando {' y '.join(razones)} (μ = {grado:.2f}).",
            datos_faltantes=[],
        )

    faltantes = []
    preguntas = []
    if h.espacio_ocupado == "desconocido":
        faltantes.append("espacio_ocupado")
        preguntas.append("si la habitación está ocupada")
    if h.luz_natural_suficiente == "desconocido":
        faltantes.append("luz_natural_suficiente")
        preguntas.append("si hay suficiente luz natural abriendo cortinas")

    if faltantes:
        return EvaluacionReglaCFE(
            regla=regla,
            estado="pendiente_confirmacion",
            grado_activacion=0.0,
            detalle="Hay luces encendidas pero faltan condiciones de ocupación o luz natural.",
            datos_faltantes=faltantes,
            accion_confirmacion=f"Confirmar {' y '.join(preguntas)} en las áreas iluminadas.",
        )

    return EvaluacionReglaCFE(
        regla=regla,
        estado="no_aplicable",
        grado_activacion=0.0,
        detalle="Iluminación en uso necesario (espacio ocupado y sin luz natural suficiente).",
        datos_faltantes=[],
    )


def _eval_ele_01(h: HechosAparatos) -> EvaluacionReglaCFE:
    regla = _MAPA_CATALOGO["CFE-ELE-01"]
    if h.electronicos_standby_cantidad is None:
        return EvaluacionReglaCFE(
            regla=regla,
            estado="pendiente_confirmacion",
            grado_activacion=0.0,
            detalle="No se ha reportado cuántos aparatos electrónicos o cargadores permanecen conectados sin uso.",
            datos_faltantes=["electronicos_standby_cantidad"],
            accion_confirmacion=(
                "Confirmar cuántos cargadores, televisores, consolas, computadoras o reguladores "
                "permanecen conectados sin utilizarse."
            ),
        )
    cantidad = int(h.electronicos_standby_cantidad)
    if cantidad <= 0:
        return EvaluacionReglaCFE(
            regla=regla,
            estado="no_aplicable",
            grado_activacion=0.0,
            detalle="No se reportan aparatos electrónicos ni cargadores conectados sin uso.",
            datos_faltantes=[],
        )
    grado = min(1.0, cantidad / 4.0)
    return EvaluacionReglaCFE(
        regla=regla,
        estado="aplicable",
        grado_activacion=round(grado, 4),
        detalle=(
            f"Se reportan {cantidad} aparato(s)/cargador(es) conectado(s) sin uso "
            f"(activación gradual μ = {grado:.2f})."
        ),
        datos_faltantes=[],
    )


def _eval_ref_01(h: HechosAparatos) -> EvaluacionReglaCFE:
    regla = _MAPA_CATALOGO["CFE-REF-01"]
    grado = 0.0
    razones = []

    if h.refri_comida_caliente == "si":
        grado = max(grado, 1.0)
        razones.append("se introducen alimentos calientes")

    if h.refri_distancia_pared_cm is not None:
        dist = float(h.refri_distancia_pared_cm)
        if dist < 10.0:
            g_dist = 1.0 if dist <= 5.0 else (10.0 - dist) / 5.0
            grado = max(grado, g_dist)
            razones.append(f"está a solo {dist:.1f} cm de la pared (< 10 cm)")

    if grado > 0.0:
        faltantes = []
        nota_extra = None
        if h.refri_distancia_pared_cm is None:
            faltantes.append("refri_distancia_pared_cm")
            nota_extra = "También conviene verificar que el refrigerador esté al menos a 10 cm de la pared."
        elif h.refri_comida_caliente == "desconocido":
            faltantes.append("refri_comida_caliente")
            nota_extra = "También conviene confirmar si se introducen alimentos calientes al refrigerador."
        return EvaluacionReglaCFE(
            regla=regla,
            estado="aplicable",
            grado_activacion=round(grado, 4),
            detalle=f"Condición desfavorable en refrigerador: {' y '.join(razones)} (μ = {grado:.2f}).",
            datos_faltantes=faltantes,
            accion_confirmacion=nota_extra,
        )

    faltantes = []
    preguntas = []
    if h.refri_distancia_pared_cm is None:
        faltantes.append("refri_distancia_pared_cm")
        preguntas.append("la distancia del refrigerador a la pared (cm)")
    if h.refri_comida_caliente == "desconocido":
        faltantes.append("refri_comida_caliente")
        preguntas.append("si se guardan alimentos calientes")

    if faltantes:
        return EvaluacionReglaCFE(
            regla=regla,
            estado="pendiente_confirmacion",
            grado_activacion=0.0,
            detalle="Faltan datos sobre la ubicación o uso del refrigerador.",
            datos_faltantes=faltantes,
            accion_confirmacion=f"Confirmar {' y '.join(preguntas)} para evaluar el hábito del refrigerador.",
        )

    return EvaluacionReglaCFE(
        regla=regla,
        estado="no_aplicable",
        grado_activacion=0.0,
        detalle=(
            f"Refrigerador a {h.refri_distancia_pared_cm:.1f} cm de la pared (>= 10 cm) "
            "y sin introducción de comida caliente."
        ),
        datos_faltantes=[],
    )


def evaluar_recomendaciones_cfe(hechos: HechosAparatos) -> ResultadoRecomendacionesCFE:
    """Evalúa todas las reglas CFE, separa pendientes por desconocidos y ordena las aplicables."""
    evaluaciones = [
        _eval_ac_01(hechos),
        _eval_ac_02(hechos),
        _eval_ac_03(hechos),
        _eval_ilu_01(hechos),
        _eval_ele_01(hechos),
        _eval_ref_01(hechos),
    ]

    aplicables = [e for e in evaluaciones if e.estado == "aplicable"]
    pendientes = [e for e in evaluaciones if e.estado == "pendiente_confirmacion"]
    no_aplicables = [e for e in evaluaciones if e.estado == "no_aplicable"]

    # Ordenamiento documentado: 1) grado desc, 2) peso de impacto desc, 3) id asc
    aplicables.sort(
        key=lambda e: (-e.grado_activacion, -e.regla.peso_impacto, e.regla.id)
    )
    pendientes.sort(key=lambda e: (-e.regla.peso_impacto, e.regla.id))
    no_aplicables.sort(key=lambda e: e.regla.id)

    return ResultadoRecomendacionesCFE(
        aplicables=aplicables,
        pendientes_confirmacion=pendientes,
        no_aplicables=no_aplicables,
    )
