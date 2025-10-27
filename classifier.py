from __future__ import annotations

import logging
from typing import Any, Dict


class DocumentClassifier:
    def __init__(self, enabled: bool, logger: logging.Logger | None = None) -> None:
        self.enabled = enabled
        self.logger = logger or logging.getLogger(__name__)
        self.keyword_map = {
            "factura": {"factura", "subtotal", "iva"},
            "contrato": {"contrato", "partes", "clausula"},
            "reporte": {"reporte", "analisis", "periodo"},
            "recibo": {"recibo", "pagador", "recibi"},
        }
        if self.enabled:
            self.logger.info("Se habilito la clasificacion automatica de documentos")

    def classify(self, text: str, fields: Dict[str, Any] | None = None) -> str:
        if not self.enabled:
            return "sin_clasificar"
        lowered = text.lower()
        scores = {label: 0 for label in self.keyword_map}
        for label, keywords in self.keyword_map.items():
            scores[label] = sum(lowered.count(keyword) for keyword in keywords)
        best_label = max(scores, key=lambda current: scores[current])
        if scores[best_label] == 0 and fields:
            if "titulo" in fields:
                titulo = str(fields["titulo"]).lower()
                for label in self.keyword_map:
                    if label in titulo:
                        best_label = label
                        break
        self.logger.info("Se asigno la clasificacion %s", best_label)
        return best_label

