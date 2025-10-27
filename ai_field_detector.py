from __future__ import annotations

import logging
import re
from typing import Any, Dict, List


class AIFieldDetector:
    def __init__(self, enabled: bool, logger: logging.Logger | None = None) -> None:
        self.enabled = enabled
        self.logger = logger or logging.getLogger(__name__)
        if self.enabled:
            self.logger.info("Se habilito la deteccion automatica de campos")

    def detect_fields(self, text: str, tables: List[Any]) -> Dict[str, Any]:
        if not self.enabled:
            return {}
        fields: Dict[str, Any] = {}
        date_match = re.search(r"(\d{4}-\d{2}-\d{2}|\d{2}/\d{2}/\d{4})", text)
        if date_match:
            fields["fecha"] = date_match.group(0)
        amount_match = re.search(r"([0-9]+[\.,][0-9]{2})", text)
        if amount_match:
            fields["total"] = amount_match.group(0)
        email_match = re.search(r"[a-zA-Z0-9_.+-]+@[a-zA-Z0-9-]+\.[a-zA-Z0-9-.]+", text)
        if email_match:
            fields["contacto"] = email_match.group(0)
        title_match = re.search(r"(Factura|Contrato|Recibo|Reporte)[^\n]{0,40}", text, flags=re.IGNORECASE)
        if title_match:
            fields["titulo"] = title_match.group(0).strip()
        if "total" not in fields and tables:
            potential_total = self._scan_tables_for_amount(tables)
            if potential_total is not None:
                fields["total"] = potential_total
        self.logger.info("Se detectaron campos: %s", list(fields.keys()))
        return fields

    def _scan_tables_for_amount(self, tables: List[Any]) -> Any:
        try:
            for table in tables:
                if hasattr(table, "values"):
                    flattened = table.values.flatten()
                    for value in flattened:
                        if isinstance(value, str) and re.search(r"[0-9]+[\.,][0-9]{2}", value):
                            return value
        except Exception as exc:  # pylint: disable=broad-except
            self.logger.warning("Se omiti la busqueda de totales en tablas por error: %s", exc)
        return None

