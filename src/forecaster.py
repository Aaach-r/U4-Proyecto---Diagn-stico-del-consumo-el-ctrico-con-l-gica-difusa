"""Envoltorio local para el modelo preentrenado Chronos-Bolt Tiny (Amazon / Hugging Face)."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Sequence

import numpy as np
import torch

from .config import CONTEXT_LENGTH, MODEL_ID, QUANTILE_LEVELS


@dataclass(frozen=True)
class PronosticoCuantiles:
    """Pronóstico probabilístico para el siguiente intervalo de 10 minutos (en Wh)."""

    p10: float
    p50: float
    p90: float
    media: float
    modelo: str = MODEL_ID


class PronosticadorChronos:
    """Carga y ejecuta localmente amazon/chronos-bolt-tiny para obtener P10, P50 y P90."""

    def __init__(self, model_id: str = MODEL_ID, device_map: str = "cpu") -> None:
        self.model_id = model_id
        self.device_map = device_map
        self._pipeline = None

    def _cargar_pipeline(self):
        if self._pipeline is None:
            from chronos import BaseChronosPipeline

            self._pipeline = BaseChronosPipeline.from_pretrained(
                self.model_id,
                device_map=self.device_map,
            )
        return self._pipeline

    def predecir_siguiente_intervalo(
        self,
        contexto_wh: Sequence[float],
    ) -> PronosticoCuantiles:
        """Recibe exactamente 144 lecturas consecutivas en Wh y devuelve P10, P50 y P90."""
        valores = np.asarray(contexto_wh, dtype=np.float32)
        if valores.ndim != 1 or len(valores) != CONTEXT_LENGTH:
            raise ValueError(
                f"Chronos requiere exactamente {CONTEXT_LENGTH} lecturas consecutivas; "
                f"se recibieron {len(valores)}."
            )
        if np.isnan(valores).any():
            raise ValueError("El vector de contexto contiene valores nulos (NaN).")

        pipeline = self._cargar_pipeline()
        tensor_ctx = torch.tensor(valores, dtype=torch.float32)

        quantiles, mean = pipeline.predict_quantiles(
            inputs=tensor_ctx,
            prediction_length=1,
            quantile_levels=list(QUANTILE_LEVELS),
        )
        # Forma esperada: quantiles -> (1, 1, 3), mean -> (1, 1)
        q_vals = quantiles[0, 0].detach().cpu().numpy().astype(float)
        mean_val = float(mean[0, 0].detach().cpu().item())

        p10, p50, p90 = float(q_vals[0]), float(q_vals[1]), float(q_vals[2])
        return PronosticoCuantiles(
            p10=p10,
            p50=p50,
            p90=p90,
            media=mean_val,
            modelo=self.model_id,
        )
