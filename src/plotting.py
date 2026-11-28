"""Generación de gráficas de funciones de pertenencia, superficie Sugeno y pronósticos H1–H3."""

from __future__ import annotations

import pathlib
from typing import Optional

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np

from .diagnostic import ResultadoDiagnostico
from .fuzzy_sugeno import (
    MFS_AMPLITUD,
    MFS_EXCESO,
    UMBRAL_ALTA,
    UMBRAL_MEDIA,
    evaluar_sugeno,
    pertenencia_trapezoidal,
)

COLORES = {
    "bajo": "#1b9e77",
    "medio": "#d95f02",
    "alto": "#d62728",
    "estrecha": "#1f77b4",
    "media": "#e69f00",
    "amplia": "#7b3294",
}


def graficar_funciones_pertenencia(
    save_path: Optional[pathlib.Path | str] = None,
    punto_exceso: Optional[float] = None,
    punto_amplitud: Optional[float] = None,
    etiqueta_punto: str = "Caso evaluado",
) -> plt.Figure:
    """Genera la figura de las funciones de pertenencia de Exceso (%) y Amplitud relativa (%)."""
    fig, axes = plt.subplots(1, 2, figsize=(12.5, 4.6), dpi=150)

    # Panel 1: Exceso (%)
    ax1 = axes[0]
    x_exc = np.linspace(0, 110, 600)
    for nombre, params in MFS_EXCESO.items():
        y = [pertenencia_trapezoidal(float(v), *params) for v in x_exc]
        ax1.plot(x_exc, y, label=nombre.capitalize(), color=COLORES[nombre], linewidth=2.4)
        ax1.fill_between(x_exc, 0, y, color=COLORES[nombre], alpha=0.10)

    # Sombreado de zonas de traslape
    ax1.axvspan(10, 30, color="#999999", alpha=0.09, linestyle="--", label="Zonas de traslape")
    ax1.axvspan(50, 75, color="#999999", alpha=0.09, linestyle="--")
    for corte in (10, 30, 50, 75):
        ax1.axvline(corte, color="#777777", linestyle=":", linewidth=0.9)

    if punto_exceso is not None:
        x_plot = min(punto_exceso, 108.0)
        ax1.axvline(x_plot, color="#111111", linestyle="--", linewidth=1.6)
        activos_e = [
            (nombre, pertenencia_trapezoidal(punto_exceso, *params))
            for nombre, params in MFS_EXCESO.items()
            if pertenencia_trapezoidal(punto_exceso, *params) > 0
        ]
        for idx_a, (nombre, mu) in enumerate(activos_e):
            ax1.scatter([x_plot], [mu], color=COLORES[nombre], edgecolor="black", s=55, zorder=5)
            dx = 8 if x_plot < 85 else -82
            dy = 10 if (len(activos_e) > 1 and idx_a == 1) else (-16 if mu > 0.85 else -14 if len(activos_e) > 1 and idx_a == 0 and abs(activos_e[0][1] - activos_e[1][1]) < 0.12 else 6)
            ax1.annotate(
                f"{nombre}: {mu:.2f}",
                xy=(x_plot, mu),
                xytext=(dx, dy),
                textcoords="offset points",
                fontsize=8.5,
                fontweight="bold",
                bbox=dict(boxstyle="round,pad=0.22", fc="white", ec=COLORES[nombre], alpha=0.94),
            )
        ax1.set_title(f"Exceso de consumo (%)\n{etiqueta_punto}: {punto_exceso:.2f}%", fontsize=11, fontweight="bold")
    else:
        ax1.set_title("Funciones de pertenencia: Exceso de consumo (%)", fontsize=11, fontweight="bold")

    ax1.set_xlabel("Exceso pronosticado (%)", fontsize=10)
    ax1.set_ylabel("Grado de pertenencia μ(x)", fontsize=10)
    ax1.set_xlim(0, 110)
    ax1.set_ylim(-0.04, 1.12)
    ax1.set_xticks([0, 10, 20, 30, 40, 50, 65, 75, 90, 110])
    ax1.grid(True, linestyle="--", alpha=0.3)
    ax1.legend(loc="lower right", fontsize=8.5, framealpha=0.92)

    # Panel 2: Amplitud relativa (%)
    ax2 = axes[1]
    x_amp = np.linspace(0, 165, 650)
    for nombre, params in MFS_AMPLITUD.items():
        y = [pertenencia_trapezoidal(float(v), *params) for v in x_amp]
        ax2.plot(x_amp, y, label=nombre.capitalize(), color=COLORES[nombre], linewidth=2.4)
        ax2.fill_between(x_amp, 0, y, color=COLORES[nombre], alpha=0.10)

    ax2.axvspan(30, 55, color="#999999", alpha=0.09, linestyle="--", label="Zonas de traslape")
    ax2.axvspan(75, 100, color="#999999", alpha=0.09, linestyle="--")
    for corte in (30, 55, 75, 100):
        ax2.axvline(corte, color="#777777", linestyle=":", linewidth=0.9)

    if punto_amplitud is not None:
        x_plot = min(punto_amplitud, 162.0)
        ax2.axvline(x_plot, color="#111111", linestyle="--", linewidth=1.6)
        activos_a = [
            (nombre, pertenencia_trapezoidal(punto_amplitud, *params))
            for nombre, params in MFS_AMPLITUD.items()
            if pertenencia_trapezoidal(punto_amplitud, *params) > 0
        ]
        for idx_a, (nombre, mu) in enumerate(activos_a):
            ax2.scatter([x_plot], [mu], color=COLORES[nombre], edgecolor="black", s=55, zorder=5)
            cerca = len(activos_a) > 1 and abs(activos_a[0][1] - activos_a[1][1]) < 0.12
            if cerca and idx_a == 0:
                dx, dy = -82, 8
            elif cerca and idx_a == 1:
                dx, dy = 8, 8
            else:
                dx = -80 if x_plot > 130 else 8
                dy = 6 if mu < 0.85 else -16
            ax2.annotate(
                f"{nombre}: {mu:.2f}",
                xy=(x_plot, mu),
                xytext=(dx, dy),
                textcoords="offset points",
                fontsize=8.5,
                fontweight="bold",
                bbox=dict(boxstyle="round,pad=0.22", fc="white", ec=COLORES[nombre], alpha=0.94),
            )
        ax2.set_title(
            f"Amplitud relativa de la banda (%)\n{etiqueta_punto}: {punto_amplitud:.2f}%",
            fontsize=11,
            fontweight="bold",
        )
    else:
        ax2.set_title("Funciones de pertenencia: Amplitud relativa de banda (%)", fontsize=11, fontweight="bold")

    ax2.set_xlabel("Amplitud relativa (P90 − P10) / referencia (%)", fontsize=10)
    ax2.set_ylabel("Grado de pertenencia μ(y)", fontsize=10)
    ax2.set_xlim(0, 165)
    ax2.set_ylim(-0.04, 1.12)
    ax2.set_xticks([0, 30, 55, 75, 87.5, 100, 125, 160])
    ax2.grid(True, linestyle="--", alpha=0.3)
    ax2.legend(loc="lower right", fontsize=8.5, framealpha=0.92)

    fig.tight_layout()
    if save_path is not None:
        p = pathlib.Path(save_path)
        p.parent.mkdir(parents=True, exist_ok=True)
        fig.savefig(p, dpi=200, bbox_inches="tight")
    return fig


def graficar_superficie_sugeno(
    save_path: Optional[pathlib.Path | str] = None,
    puntos: Optional[list[tuple[str, float, float]]] = None,
) -> plt.Figure:
    """Mapa de calor y curvas de nivel de la superficie de decisión Sugeno [0, 100]."""
    xs = np.linspace(0, 100, 121)
    ys = np.linspace(0, 165, 133)
    Z = np.zeros((len(ys), len(xs)))
    for i, amp in enumerate(ys):
        for j, exc in enumerate(xs):
            Z[i, j] = evaluar_sugeno(float(exc), float(amp)).prioridad

    fig, ax = plt.subplots(figsize=(8.6, 5.4), dpi=150)
    im = ax.imshow(
        Z,
        origin="lower",
        aspect="auto",
        extent=[xs[0], xs[-1], ys[0], ys[-1]],
        cmap="RdYlGn_r",
        vmin=0,
        vmax=100,
    )
    cbar = fig.colorbar(im, ax=ax, pad=0.02)
    cbar.set_label("Prioridad de verificación Sugeno (0–100)", fontsize=10)

    cs = ax.contour(xs, ys, Z, levels=[UMBRAL_MEDIA, UMBRAL_ALTA], colors=["#1f3b73", "#660000"], linewidths=2.0)
    ax.clabel(cs, fmt={UMBRAL_MEDIA: "Corte Media (35)", UMBRAL_ALTA: "Corte Alta (70)"}, fontsize=9, inline=True)

    if puntos:
        offsets_custom = {
            "H1": (10, -14),
            "C1": (10, 8),
            "H2": (10, 4),
            "H3": (10, -14),
            "C2": (9, 8),
            "C6": (9, 8),
            "C3": (9, 8),
        }
        for etiqueta, exc, amp in puntos:
            exc_c = min(exc, 99.0)
            amp_c = min(amp, 162.0)
            ax.scatter([exc_c], [amp_c], s=75, color="white", edgecolor="black", linewidth=1.6, zorder=6)
            dx, dy = offsets_custom.get(etiqueta, (-36 if exc_c > 85 else 8, -14 if amp_c > 148 else 8))
            ax.annotate(
                etiqueta,
                xy=(exc_c, amp_c),
                xytext=(dx, dy),
                textcoords="offset points",
                fontsize=8.5,
                fontweight="bold",
                color="black",
                bbox=dict(boxstyle="round,pad=0.2", fc="white", ec="black", alpha=0.90),
            )

    ax.set_title("Superficie de decisión Sugeno y casos evaluados (H1–H3, C1–C3, C6)", fontsize=11.5, fontweight="bold")
    ax.set_xlabel("Exceso pronosticado (%)", fontsize=10)
    ax.set_ylabel("Amplitud relativa de la banda (%)", fontsize=10)
    fig.tight_layout()

    if save_path is not None:
        p = pathlib.Path(save_path)
        p.parent.mkdir(parents=True, exist_ok=True)
        fig.savefig(p, dpi=200, bbox_inches="tight")
    return fig


def graficar_pronostico_historico(
    diag: ResultadoDiagnostico,
    save_path: Optional[pathlib.Path | str] = None,
    ultimas_n: int = 36,
) -> plt.Figure:
    """Grafica las últimas horas del contexto, pronóstico P10–P50–P90, habitual y lectura real."""
    if diag.ventana is None or not diag.ventana.historial_suficiente:
        raise ValueError("No hay ventana histórica válida para graficar.")

    fechas = diag.ventana.contexto_fechas[-ultimas_n:]
    valores = diag.ventana.contexto_valores[-ultimas_n:]
    t_obj = diag.ventana.objetivo

    fig, ax = plt.subplots(figsize=(9.2, 4.2), dpi=150)
    ax.plot(fechas, valores, marker="o", markersize=3.5, linewidth=1.8, color="#2c5282", label="Histórico observado (Appliances)")

    if diag.referencia is not None:
        ax.axhline(
            diag.referencia,
            color="#2f855a",
            linestyle="--",
            linewidth=1.7,
            label=f"Consumo habitual (mediana 14d = {diag.referencia:.1f} Wh)",
        )

    if diag.p10 is not None and diag.p50 is not None and diag.p90 is not None:
        ax.vlines(t_obj, diag.p10, diag.p90, color="#dd6b20", linewidth=5.5, alpha=0.45, label=f"Banda P10–P90 ({diag.p10:.1f}–{diag.p90:.1f} Wh)")
        ax.scatter([t_obj], [diag.p50], color="#dd6b20", edgecolor="black", s=95, zorder=6, label=f"Pronóstico central P50 ({diag.p50:.1f} Wh)")

    if diag.lectura_real is not None:
        ax.scatter(
            [t_obj],
            [diag.lectura_real],
            marker="*",
            color="#c53030",
            edgecolor="black",
            s=170,
            zorder=7,
            label=f"Lectura real ({diag.lectura_real:.1f} Wh)",
        )

    prio_txt = (
        f"Prioridad: {diag.sugeno.prioridad:.2f} ({diag.sugeno.nivel})"
        if diag.sugeno is not None
        else "Prioridad: sin calcular"
    )
    ax.set_title(f"{diag.titulo} — Corte {diag.ventana.corte_utilizado.strftime('%d/%m/%Y %H:%M')} | {prio_txt}", fontsize=11, fontweight="bold")
    ax.set_xlabel("Fecha y hora (últimas 6 h + intervalo objetivo)", fontsize=9.5)
    ax.set_ylabel("Consumo agregado (Wh / 10 min)", fontsize=9.5)
    ax.grid(True, linestyle="--", alpha=0.3)
    ax.legend(loc="best", fontsize=8.3, framealpha=0.93)
    fig.autofmt_xdate(rotation=25)
    fig.tight_layout()

    if save_path is not None:
        p = pathlib.Path(save_path)
        p.parent.mkdir(parents=True, exist_ok=True)
        fig.savefig(p, dpi=200, bbox_inches="tight")
    return fig


def graficar_comparacion_errores(
    resultados_h: list[ResultadoDiagnostico],
    save_path: Optional[pathlib.Path | str] = None,
) -> plt.Figure:
    """Gráfico de barras comparando |P50 - real| (Chronos) vs |última lectura - real| en H1–H3."""
    etiquetas = [r.titulo for r in resultados_h]
    err_c = [r.error_absoluto_chronos or 0.0 for r in resultados_h]
    err_u = [r.error_absoluto_ultima_lectura or 0.0 for r in resultados_h]

    x = np.arange(len(etiquetas))
    ancho = 0.35

    fig, ax = plt.subplots(figsize=(8.0, 4.2), dpi=150)
    b1 = ax.bar(x - ancho / 2, err_c, ancho, label="Chronos-Bolt Tiny |P50 − real|", color="#2b6cb0")
    b2 = ax.bar(x + ancho / 2, err_u, ancho, label="Última lectura |última − real|", color="#718096")

    for barra in list(b1) + list(b2):
        h = barra.get_height()
        ax.annotate(
            f"{h:.2f} Wh",
            xy=(barra.get_x() + barra.get_width() / 2, h),
            xytext=(0, 3),
            textcoords="offset points",
            ha="center",
            va="bottom",
            fontsize=8.8,
            fontweight="bold",
        )

    ax.set_title("Comparación de error absoluto en los cortes históricos H1–H3", fontsize=11.5, fontweight="bold")
    ax.set_ylabel("Error absoluto (Wh)", fontsize=10)
    ax.set_xticks(x)
    ax.set_xticklabels(etiquetas, fontsize=10)
    ax.set_ylim(0, max(err_c + err_u) * 1.22 + 2)
    ax.grid(axis="y", linestyle="--", alpha=0.35)
    ax.legend(loc="upper right", fontsize=9)
    fig.tight_layout()

    if save_path is not None:
        p = pathlib.Path(save_path)
        p.parent.mkdir(parents=True, exist_ok=True)
        fig.savefig(p, dpi=200, bbox_inches="tight")
    return fig
