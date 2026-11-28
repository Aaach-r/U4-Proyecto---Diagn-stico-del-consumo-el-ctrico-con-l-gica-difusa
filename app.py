

from __future__ import annotations

import pathlib
import sys

if __name__ == "__main__":
    from streamlit import runtime

    if not runtime.exists():
       
        from streamlit.web import cli as stcli

        sys.argv = [
            "streamlit",
            "run",
            str(pathlib.Path(__file__).resolve()),
            "--theme.base=light",
            *sys.argv[1:],
        ]
        sys.exit(stcli.main())

import matplotlib.pyplot as plt
import pandas as pd
import streamlit as st

ROOT_DIR = pathlib.Path(__file__).resolve().parent
if str(ROOT_DIR) not in sys.path:
    sys.path.insert(0, str(ROOT_DIR))

from src.cfe_rules import (
    CATALOGO_REGLAS_CFE,
    CRITERIO_ORDENAMIENTO,
    NOTA_SUBMEDICION,
    HechosAparatos,
)
from src.config import (
    CASOS_HISTORICOS,
    DATASET_CSV,
    URL_CFE_LUZ,
    URL_CFE_SOMOS,
    URL_DATASET_HF,
    URL_DATASET_UCI,
    URL_MODELO_HF,
)
from src.data_loader import cargar_historico
from src.diagnostic import (
    ResultadoDiagnostico,
    diagnosticar_controlado,
    diagnosticar_corte_historico,
    obtener_casos_controlados_oficiales,
)
from src.forecaster import PronosticadorChronos
from src.fuzzy_sugeno import REGLAS_SUGENO
from src.plotting import (
    graficar_funciones_pertenencia,
    graficar_pronostico_historico,
    graficar_superficie_sugeno,
)


@st.cache_data(show_spinner="Cargando histórico de consumo eléctrico...")
def _obtener_datos() -> pd.DataFrame:
    return cargar_historico(DATASET_CSV)


@st.cache_resource(show_spinner="Cargando modelo local Chronos-Bolt Tiny...")
def _obtener_modelo() -> PronosticadorChronos:
    modelo = PronosticadorChronos()
    modelo._cargar_pipeline()
    return modelo


def _color_nivel(nivel: str) -> str:
    return {"Baja": "#1b9e77", "Media": "#d97706", "Alta": "#dc2626"}.get(nivel, "#4b5563")


def _formulario_hechos_aparatos(
    prefijo: str,
    inicial: HechosAparatos,
) -> HechosAparatos:
    """Renderiza controles separados para reportar hábitos y estado de aparatos (con opción desconocido)."""
    opciones_bin = ["desconocido", "si", "no"]
    etiquetas_bin = {"desconocido": "Desconocido", "si": "Sí", "no": "No"}

    def _sel_bin(label: str, valor: str, key: str) -> str:
        idx = opciones_bin.index(valor) if valor in opciones_bin else 0
        return st.selectbox(
            label,
            opciones_bin,
            index=idx,
            format_func=lambda v: etiquetas_bin[v],
            key=f"{prefijo}_{key}",
        )

    st.caption(
        "Reporte por separado los hábitos y estados observables de los aparatos. "
        "Seleccione «Desconocido» cuando no cuente con el dato."
    )
    c1, c2 = st.columns(2)
    with c1:
        st.markdown("**Aire acondicionado**")
        ac_enc = _sel_bin("¿Está encendido el aire acondicionado?", inicial.ac_encendido, "ac_enc")
        temp_conocida = st.checkbox(
            "Conozco la temperatura configurada (°C)",
            value=inicial.ac_temperatura_c is not None,
            key=f"{prefijo}_temp_ok",
        )
        ac_temp = (
            st.number_input(
                "Temperatura del termostato (°C)",
                min_value=14.0,
                max_value=32.0,
                value=float(inicial.ac_temperatura_c) if inicial.ac_temperatura_c is not None else 24.0,
                step=0.5,
                key=f"{prefijo}_ac_temp",
            )
            if temp_conocida
            else None
        )
        ac_ocu = _sel_bin("¿La habitación con aire está ocupada?", inicial.ac_habitacion_ocupada, "ac_ocu")
        ac_cer = _sel_bin("¿Puertas y ventanas están cerradas/aisladas?", inicial.ac_habitacion_cerrada, "ac_cer")
        filtro_conocido = st.checkbox(
            "Conozco hace cuántos días se limpió el filtro",
            value=inicial.ac_dias_sin_limpiar_filtro is not None,
            key=f"{prefijo}_filtro_ok",
        )
        ac_filtro = (
            int(
                st.number_input(
                    "Días desde la última limpieza del filtro",
                    min_value=0,
                    max_value=180,
                    value=int(inicial.ac_dias_sin_limpiar_filtro)
                    if inicial.ac_dias_sin_limpiar_filtro is not None
                    else 10,
                    step=1,
                    key=f"{prefijo}_ac_filtro",
                )
            )
            if filtro_conocido
            else None
        )

    with c2:
        st.markdown("**Iluminación, electrónicos y refrigerador**")
        luz_enc = _sel_bin("¿Hay luces artificiales encendidas?", inicial.luces_encendidas, "luz_enc")
        esp_ocu = _sel_bin("¿El espacio iluminado está ocupado?", inicial.espacio_ocupado, "esp_ocu")
        luz_nat = _sel_bin("¿Hay luz natural suficiente abriendo cortinas?", inicial.luz_natural_suficiente, "luz_nat")

        sb_conocido = st.checkbox(
            "Conozco cuántos electrónicos/cargadores están conectados sin uso",
            value=inicial.electronicos_standby_cantidad is not None,
            key=f"{prefijo}_sb_ok",
        )
        sb_cant = (
            int(
                st.number_input(
                    "Cantidad de electrónicos/cargadores sin uso conectados",
                    min_value=0,
                    max_value=20,
                    value=int(inicial.electronicos_standby_cantidad)
                    if inicial.electronicos_standby_cantidad is not None
                    else 0,
                    step=1,
                    key=f"{prefijo}_sb_cant",
                )
            )
            if sb_conocido
            else None
        )

        refri_conocido = st.checkbox(
            "Conozco la distancia del refrigerador a la pared (cm)",
            value=inicial.refri_distancia_pared_cm is not None,
            key=f"{prefijo}_refri_ok",
        )
        refri_dist = (
            float(
                st.number_input(
                    "Distancia del refrigerador a la pared (cm)",
                    min_value=0.0,
                    max_value=50.0,
                    value=float(inicial.refri_distancia_pared_cm)
                    if inicial.refri_distancia_pared_cm is not None
                    else 12.0,
                    step=1.0,
                    key=f"{prefijo}_refri_dist",
                )
            )
            if refri_conocido
            else None
        )
        refri_cal = _sel_bin("¿Se introdujo comida caliente al refrigerador?", inicial.refri_comida_caliente, "refri_cal")

    return HechosAparatos(
        ac_encendido=ac_enc,  
        ac_temperatura_c=ac_temp,
        ac_habitacion_ocupada=ac_ocu,  
        ac_habitacion_cerrada=ac_cer,  
        ac_dias_sin_limpiar_filtro=ac_filtro,
        luces_encendidas=luz_enc,  
        espacio_ocupado=esp_ocu,  
        luz_natural_suficiente=luz_nat,  
        electronicos_standby_cantidad=sb_cant,
        refri_distancia_pared_cm=refri_dist,
        refri_comida_caliente=refri_cal,  
    )


def _mostrar_diagnostico(diag: ResultadoDiagnostico, mostrar_lectura_real: bool = True) -> None:
    """Renderiza tarjetas de métricas, traza Sugeno, gráficas y recomendaciones CFE."""
    if diag.ventana is not None and diag.ventana.corte_ajustado and diag.ventana.motivo_ajuste:
        st.warning(diag.ventana.motivo_ajuste)

    if diag.ventana is not None and not diag.ventana.historial_suficiente:
        st.error(diag.ventana.mensaje_historial)
    else:
        col1, col2, col3, col4, col5 = st.columns(5)
        col1.metric("Pronóstico P10", f"{diag.p10:.2f} Wh" if diag.p10 is not None else "N/D")
        col2.metric("Pronóstico P50 (central)", f"{diag.p50:.2f} Wh" if diag.p50 is not None else "N/D")
        col3.metric("Pronóstico P90", f"{diag.p90:.2f} Wh" if diag.p90 is not None else "N/D")
        col4.metric(
            "Consumo habitual (ref.)",
            f"{diag.referencia:.2f} Wh" if diag.referencia is not None else "Sin dato",
        )
        if diag.sugeno is not None:
            col5.metric(
                "Prioridad Sugeno",
                f"{diag.sugeno.prioridad:.2f} / 100",
                delta=f"Nivel {diag.sugeno.nivel}",
            )
        else:
            col5.metric("Prioridad Sugeno", "Sin calcular")

    # Bloque de inferencia Sugeno
    st.subheader("1. Evaluación difusa (Sugeno de orden cero)")
    if diag.sugeno is not None:
        s = diag.sugeno
        color = _color_nivel(s.nivel)
        st.markdown(
            f"""
            <div style="padding:12px 16px;border-radius:8px;border-left:6px solid {color};background-color:#f8fafc;">
              <strong>Prioridad de verificación:</strong> {s.prioridad:.2f} / 100
              (<span style="color:{color};font-weight:700;">{s.nivel.upper()}</span>)<br/>
              <strong>Entradas calculadas:</strong> Exceso = <code>{s.exceso_pct:.2f}%</code> |
              Amplitud relativa = <code>{s.amplitud_pct:.2f}%</code><br/>
              <strong>Interpretación:</strong> {s.interpretacion}
            </div>
            """,
            unsafe_allow_html=True,
        )

        g1, g2 = st.columns(2)
        with g1:
            st.markdown("**Grados de pertenencia — Exceso (%)**")
            st.dataframe(
                pd.DataFrame(
                    [{"Término": k.capitalize(), "μ(Exceso)": round(v, 4)} for k, v in s.grados_exceso.items()]
                ),
                use_container_width=True,
                hide_index=True,
            )
        with g2:
            st.markdown("**Grados de pertenencia — Amplitud relativa (%)**")
            st.dataframe(
                pd.DataFrame(
                    [{"Término": k.capitalize(), "μ(Amplitud)": round(v, 4)} for k, v in s.grados_amplitud.items()]
                ),
                use_container_width=True,
                hide_index=True,
            )

        st.markdown("**Traza de las reglas Sugeno activadas (T-norma mínimo y promedio ponderado)**")
        df_reglas = pd.DataFrame(
            [
                {
                    "Regla": r.id,
                    "Antecedente": f"Exceso {r.termino_exceso} ∧ Banda {r.termino_amplitud}",
                    "μ(Exceso)": round(r.mu_exceso, 4),
                    "μ(Amplitud)": round(r.mu_amplitud, 4),
                    "Fuerza w = min": round(r.fuerza_activacion, 4),
                    "Constante z": r.constante_z,
                    "w · z": round(r.aporte_ponderado, 4),
                    "Activa": "Sí" if r.activa else "No",
                }
                for r in s.reglas
            ]
        )
        st.dataframe(df_reglas, use_container_width=True, hide_index=True)
        st.latex(
            rf"\text{{Prioridad}} = \frac{{\sum w_i z_i}}{{\sum w_i}} = "
            rf"\frac{{{s.suma_ponderada:.4f}}}{{{s.suma_fuerzas:.4f}}} = {s.prioridad:.2f}"
        )

        fig_mf = graficar_funciones_pertenencia(
            punto_exceso=s.exceso_pct,
            punto_amplitud=s.amplitud_pct,
            etiqueta_punto=diag.caso_id,
        )
        st.pyplot(fig_mf, clear_figure=True)
        plt.close(fig_mf)
    elif diag.mensaje_error_prioridad:
        st.warning(f"**Prioridad sin calcular:** {diag.mensaje_error_prioridad}")

    # Bloque de evaluación posterior (solo modo histórico)
    if diag.modo == "historico" and diag.ventana is not None and diag.ventana.historial_suficiente:
        st.subheader("2. Comparación posterior con la lectura real reservada")
        if mostrar_lectura_real and diag.lectura_real is not None:
            e1, e2, e3, e4 = st.columns(4)
            e1.metric("Lectura real (objetivo)", f"{diag.lectura_real:.2f} Wh")
            e2.metric("Última lectura disponible", f"{diag.ultima_lectura:.2f} Wh")
            e3.metric("Error absoluto Chronos |P50 − real|", f"{diag.error_absoluto_chronos:.2f} Wh")
            e4.metric(
                "Error absoluto última lectura",
                f"{diag.error_absoluto_ultima_lectura:.2f} Wh",
            )
            fig_h = graficar_pronostico_historico(diag)
            st.pyplot(fig_h, clear_figure=True)
            plt.close(fig_h)
        else:
            st.info("Active la casilla «Revelar lectura real y comparar error» para inspeccionar el resultado real.")

    # Bloque de recomendaciones CFE
    num_rec = "3" if (diag.modo == "historico" and diag.ventana is not None and diag.ventana.historial_suficiente) else "2"
    st.subheader(f"{num_rec}. Recomendaciones de ahorro respaldadas por la CFE")
    if diag.recomendaciones is not None:
        recs = diag.recomendaciones
        if recs.aplicables:
            for item in recs.aplicables:
                st.success(
                    f"**[{item.regla.id} | Activación μ = {item.grado_activacion:.2f}] "
                    f"{item.regla.equipo_habito}**\n\n"
                    f"- **Acción recomendada:** {item.regla.accion}\n"
                    f"- **Condición detectada:** {item.detalle}\n"
                    f"- **Respaldo CFE:** *{item.regla.fuente_documento}* — {item.regla.fuente_pagina_seccion}"
                )
        else:
            st.info("No se activaron recomendaciones CFE con los hechos confirmados actualmente.")

        if recs.pendientes_confirmacion:
            st.markdown("**Confirmaciones requeridas por respuestas desconocidas:**")
            for item in recs.pendientes_confirmacion:
                st.warning(
                    f"**[{item.regla.id} — {item.regla.equipo_habito}]** "
                    f"{item.accion_confirmacion} *(Datos faltantes: {', '.join(item.datos_faltantes)})*"
                )

        with st.expander("Criterio de ordenamiento y aclaración sobre consumo agregado"):
            st.markdown(f"- **Ordenamiento:** {recs.criterio_ordenamiento}")
            st.markdown(f"- **Atribución de consumo:** {recs.nota_submedicion}")

    with st.expander("Mensaje completo de diagnóstico (texto exportable)"):
        st.code(diag.resumen_texto, language="text")


def main() -> None:
    st.set_page_config(
        page_title="Diagnóstico Eléctrico con Lógica Difusa",
        page_icon="",
        layout="wide",
    )
    st.title("⚡ Diagnóstico del Consumo Eléctrico con Lógica Difusa")
    st.caption(
        "Tecnológico Nacional de México · Campus Culiacán | Pronóstico con Chronos-Bolt Tiny, "
        "inferencia difusa Sugeno de orden cero y recomendaciones respaldadas por la CFE."
    )

    # Soporte opcional por parámetros de consulta para enlace directo / evidencia reproducible
    vista_qp = st.query_params.get("vista")
    caso_qp = st.query_params.get("caso")
    if vista_qp == "controlado" and caso_qp:
        mapa_id = {c["id"]: c for c in obtener_casos_controlados_oficiales()}
        if caso_qp in mapa_id:
            caso = mapa_id[caso_qp]
            st.info(f"Vista directa — Prueba controlada **{caso['titulo']}** · Esperado: {caso['esperado_resumen']}")
            diag_qp = diagnosticar_controlado(
                caso_id=caso["id"],
                titulo=caso["titulo"],
                p10=caso["p10"],
                p50=caso["p50"],
                p90=caso["p90"],
                referencia=caso["referencia"],
                hechos=caso["hechos"],
            )
            _mostrar_diagnostico(diag_qp, mostrar_lectura_real=False)
            return
    elif vista_qp == "historico" and caso_qp:
        mapa_h = {c["id"]: c for c in CASOS_HISTORICOS}
        if caso_qp in mapa_h:
            cfg = mapa_h[caso_qp]
            df = _obtener_datos()
            modelo = _obtener_modelo()
            st.info(
                f"Vista directa — Corte histórico **{cfg['nombre']}** "
                f"({cfg['corte_texto']} → {cfg['objetivo_texto']})"
            )
            diag_h = diagnosticar_corte_historico(
                df=df,
                pronosticador=modelo,
                caso_id=cfg["id"],
                titulo=cfg["nombre"],
                corte_solicitado=cfg["corte_iso"],
                hechos=None,
                permitir_ajuste_corte=True,
            )
            _mostrar_diagnostico(diag_h, mostrar_lectura_real=True)
            return

    tab_hist, tab_ctrl, tab_diseno = st.tabs(
        [
            "Pronóstico histórico (H1–H3 y libre)",
            "Pruebas controladas (C1–C5 y traslape)",
            "Diseño difuso y catálogo CFE",
        ]
    )

    # ------------------------------------------------------------------
    # TAB 1: PRONÓSTICO HISTÓRICO
    # ------------------------------------------------------------------
    with tab_hist:
        st.markdown(
            "Pronostica los próximos 10 minutos con **Chronos-Bolt Tiny** a partir de **144 lecturas "
            "consecutivas** (24 horas) y compara contra la mediana de los **14 días previos** en la misma franja."
        )
        df = _obtener_datos()

        opciones_h = {c["nombre"]: c for c in CASOS_HISTORICOS}
        opciones_h["Personalizado (cualquier corte del histórico)"] = None  # type: ignore[assignment]
        seleccion = st.selectbox("Seleccionar escenario histórico", list(opciones_h.keys()))

        if opciones_h[seleccion] is not None:
            caso_cfg = opciones_h[seleccion]
            corte_elegido = pd.Timestamp(caso_cfg["corte_iso"])
            caso_id = caso_cfg["id"]
            titulo = caso_cfg["nombre"]
            st.info(
                f"Corte oficial: **{caso_cfg['corte_texto']}** → Lectura a pronosticar: **{caso_cfg['objetivo_texto']}**"
            )
        else:
            fechas_disp = df["date"].dt.strftime("%Y-%m-%d %H:%M").tolist()
            default_idx = min(2500, len(fechas_disp) - 2)
            fecha_str = st.selectbox("Última lectura disponible (corte)", fechas_disp, index=default_idx)
            corte_elegido = pd.Timestamp(fecha_str)
            caso_id = "H-CUSTOM"
            titulo = f"Corte personalizado ({corte_elegido.strftime('%d/%m/%Y %H:%M')})"

        permitir_ajuste = st.checkbox(
            "Si el corte incumple continuidad (144 lecturas) o referencia (14 días), avanzar al siguiente corte válido",
            value=True,
        )
        revelar_real = st.checkbox("Revelar lectura real y comparar error absoluto después del pronóstico", value=True)

        with st.expander("Hechos reportados sobre aparatos y hábitos (opcional, evaluados por separado)", expanded=False):
            hechos_hist = _formulario_hechos_aparatos("hist", HechosAparatos())

        if st.button("Ejecutar pronóstico y diagnóstico", type="primary", key="btn_hist"):
            modelo = _obtener_modelo()
            diag = diagnosticar_corte_historico(
                df=df,
                pronosticador=modelo,
                caso_id=caso_id,
                titulo=titulo,
                corte_solicitado=corte_elegido,
                hechos=hechos_hist,
                permitir_ajuste_corte=permitir_ajuste,
            )
            _mostrar_diagnostico(diag, mostrar_lectura_real=revelar_real)

    # ------------------------------------------------------------------
    # TAB 2: PRUEBAS CONTROLADAS C1–C5 + C6 TRASLAPE
    # ------------------------------------------------------------------
    with tab_ctrl:
        st.markdown(
            "Carga directamente valores de **P10, P50, P90 y referencia** para comprobar las reglas de Sugeno "
            "y el manejo de respuestas desconocidas o referencia faltante."
        )
        casos_ctrl = obtener_casos_controlados_oficiales()
        mapa_ctrl = {c["titulo"]: c for c in casos_ctrl}
        sel_ctrl = st.selectbox("Cargar escenario controlado", list(mapa_ctrl.keys()))
        caso = mapa_ctrl[sel_ctrl]
        st.caption(f"Resultado esperado: {caso['esperado_resumen']}")

        k_prefix = f"ctrl_{caso['id']}"
        c1, c2, c3, c4 = st.columns(4)
        p10 = c1.number_input("P10 (Wh)", min_value=0.0, value=float(caso["p10"]), step=2.0, key=f"{k_prefix}_p10")
        p50 = c2.number_input("P50 (Wh)", min_value=0.0, value=float(caso["p50"]), step=2.0, key=f"{k_prefix}_p50")
        p90 = c3.number_input("P90 (Wh)", min_value=0.0, value=float(caso["p90"]), step=2.0, key=f"{k_prefix}_p90")
        tiene_ref = c4.checkbox(
            "Referencia disponible",
            value=caso["referencia"] is not None,
            key=f"{k_prefix}_has_ref",
        )
        referencia = (
            c4.number_input(
                "Referencia habitual (Wh)",
                min_value=0.0,
                value=float(caso["referencia"]) if caso["referencia"] is not None else 80.0,
                step=5.0,
                key=f"{k_prefix}_ref",
            )
            if tiene_ref
            else None
        )

        with st.expander("Hechos reportados sobre aparatos para este escenario", expanded=True):
            hechos_ctrl = _formulario_hechos_aparatos(k_prefix, caso["hechos"])

        diag_ctrl = diagnosticar_controlado(
            caso_id=caso["id"],
            titulo=caso["titulo"],
            p10=p10,
            p50=p50,
            p90=p90,
            referencia=referencia,
            hechos=hechos_ctrl,
        )
        _mostrar_diagnostico(diag_ctrl, mostrar_lectura_real=False)

    # ------------------------------------------------------------------
    # TAB 3: DISEÑO DIFUSO Y CATÁLOGO CFE
    # ------------------------------------------------------------------
    with tab_diseno:
        st.subheader("Funciones de pertenencia y superficie de decisión Sugeno")
        fig_mfs = graficar_funciones_pertenencia()
        st.pyplot(fig_mfs, clear_figure=True)
        plt.close(fig_mfs)

        col_m, col_s = st.columns([1.05, 1.15])
        with col_m:
            st.markdown("**Matriz de 9 reglas de Sugeno de orden cero**")
            st.dataframe(
                pd.DataFrame(
                    [
                        {
                            "ID": r["id"],
                            "Exceso": str(r["exceso"]).capitalize(),
                            "Banda": str(r["amplitud"]).capitalize(),
                            "Salida z": r["z"],
                            "Justificación": r["justificacion"],
                        }
                        for r in REGLAS_SUGENO
                    ]
                ),
                use_container_width=True,
                hide_index=True,
            )
            st.markdown(
                "**Escala de interpretación:** Baja `[0, 35)` · Media `[35, 70)` · Alta `[70, 100]`"
            )
        with col_s:
            fig_sup = graficar_superficie_sugeno(
                puntos=[
                    ("C1", 0.0, 60.0),
                    ("C2", 50.0, 60.0),
                    ("C3", 80.0, 100.0),
                    ("C6", 65.0, 87.5),
                ]
            )
            st.pyplot(fig_sup, clear_figure=True)
            plt.close(fig_sup)

        st.subheader("Registro de reglas de recomendación respaldadas por la CFE")
        st.dataframe(
            pd.DataFrame(
                [
                    {
                        "ID": r.id,
                        "Equipo / Hábito": r.equipo_habito,
                        "Activación": r.tipo_activacion,
                        "Entradas": ", ".join(r.entradas_requeridas),
                        "Antecedente": r.antecedente,
                        "Acción": r.accion,
                        "Fuente y página": f"{r.fuente_documento} — {r.fuente_pagina_seccion}",
                        "Umbrales del documento": r.umbrales_documento,
                        "Umbrales del equipo": r.umbrales_equipo,
                    }
                    for r in CATALOGO_REGLAS_CFE
                ]
            ),
            use_container_width=True,
            hide_index=True,
        )
        st.info(f"**Ordenamiento:** {CRITERIO_ORDENAMIENTO}\n\n**Submedición:** {NOTA_SUBMEDICION}")
        st.markdown(
            f"**Enlaces oficiales del proyecto:** "
            f"[Chronos-Bolt Tiny]({URL_MODELO_HF}) · "
            f"[Dataset Hugging Face]({URL_DATASET_HF}) · "
            f"[Ficha UCI]({URL_DATASET_UCI}) · "
            f"[Somos más que ahorro (CFE)]({URL_CFE_SOMOS}) · "
            f"[¡Y se hizo la luz! (CFE)]({URL_CFE_LUZ})"
        )


if __name__ == "__main__":
    main()
