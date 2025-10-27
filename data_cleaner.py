from __future__ import annotations

import logging
from typing import Any, Dict

try:
    import pandas as pd  # type: ignore[import]
except ImportError:  # pragma: no cover
    pd = None  # type: ignore


class DataCleaner:
    def __init__(self, logger: logging.Logger | None = None) -> None:
        self.logger = logger or logging.getLogger(__name__)

    def clean_document(self, payload: Dict[str, Any]) -> Dict[str, Any]:
        cleaned = dict(payload)
        text = cleaned.get("text", "")
        cleaned["text"] = text.strip()
        tables = cleaned.get("tables")
        if pd is not None and isinstance(tables, list):
            cleaned_tables = []
            for table in tables:
                if hasattr(table, "astype"):
                    table = table.replace({"\n": " "}, regex=True)
                    table = table.drop_duplicates()
                    cleaned_tables.append(table)
                else:
                    cleaned_tables.append(table)
            cleaned["tables"] = cleaned_tables
        self.logger.info("Se limpio la estructura del documento")
        return cleaned

