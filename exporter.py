from __future__ import annotations

import json
import logging
import re
from datetime import datetime
from pathlib import Path
from typing import Any, Dict, List

try:
    import pandas as pd  # type: ignore[import]
except ImportError:  # pragma: no cover
    pd = None  # type: ignore

try:
    from sqlalchemy import create_engine  # type: ignore[import]
except ImportError:  # pragma: no cover
    create_engine = None  # type: ignore


class ExportCoordinator:
    def __init__(self, logger: logging.Logger | None = None) -> None:
        self.logger = logger or logging.getLogger(__name__)

    def export_batch(self, batch: List[Dict[str, Any]], context) -> Path | None:
        output_dir = Path(context.output_dir)
        output_dir.mkdir(parents=True, exist_ok=True)
        generated_files: List[Path] = []
        formatos_utilizados: List[str] = []
        if "excel" in context.formats:
            excel_files = self._export_excel(batch, output_dir)
            generated_files.extend(excel_files)
            if excel_files:
                formatos_utilizados.append("excel")
        if "csv" in context.formats:
            csv_files = self._export_csv(batch, output_dir)
            generated_files.extend(csv_files)
            if csv_files:
                formatos_utilizados.append("csv")
        if "database" in context.formats:
            db_items = self._export_database(batch, context)
            if db_items:
                formatos_utilizados.append("database")
        if not batch:
            return None
        summary = self._build_summary(batch, generated_files, sorted(set(formatos_utilizados)))
        summary_path = self._write_summary(summary, output_dir)
        self.logger.info("Se genero el informe de procesamiento en %s", summary_path.name)
        return summary_path

    def _export_excel(self, batch: List[Dict[str, Any]], output_dir: Path) -> List[Path]:
        if pd is None:
            self.logger.warning("Se omiti la exportacion a Excel por falta de pandas")
            return []
        generated: List[Path] = []
        for doc_index, doc in enumerate(batch, start=1):
            flattened = self._flatten_document(doc)
            file_stem = self._build_file_stem(doc, doc_index)
            excel_path = output_dir / f"{file_stem}.xlsx"
            with pd.ExcelWriter(excel_path, engine="openpyxl") as writer:
                pd.DataFrame([flattened]).to_excel(writer, index=False, sheet_name="documento")
                tables = doc.get("tables") or []
                for table_index, table in enumerate(tables, start=1):
                    sheet_name = f"tabla_{table_index}"
                    if hasattr(table, "to_excel"):
                        table.to_excel(writer, sheet_name=sheet_name, index=False)
                fields = doc.get("detected_fields") or {}
                if fields:
                    pd.DataFrame([fields]).to_excel(writer, index=False, sheet_name="campos")
            self.logger.info("Se exporto %s a Excel", excel_path.name)
            generated.append(excel_path)
        return generated

    def _export_csv(self, batch: List[Dict[str, Any]], output_dir: Path) -> List[Path]:
        if pd is None:
            self.logger.warning("Se omiti la exportacion a CSV por falta de pandas")
            return []
        generated: List[Path] = []
        for doc_index, doc in enumerate(batch, start=1):
            flattened = self._flatten_document(doc)
            file_stem = self._build_file_stem(doc, doc_index)
            csv_path = output_dir / f"{file_stem}.csv"
            pd.DataFrame([flattened]).to_csv(csv_path, index=False, sep=";")
            self.logger.info("Se exporto %s a CSV", csv_path.name)
            generated.append(csv_path)
        return generated

    def _export_database(self, batch: List[Dict[str, Any]], context) -> List[str]:
        if create_engine is None or pd is None:
            self.logger.warning("Se omiti la exportacion a base de datos por dependencias faltantes")
            return []
        database_cfg = context.database_cfg or {}
        dsn = database_cfg.get("dsn")
        if not dsn:
            self.logger.warning("Se omiti la exportacion a base de datos por falta de DSN")
            return []
        engine = create_engine(dsn)
        documents_df = pd.DataFrame([self._flatten_document(doc) for doc in batch])
        documents_df.to_sql("documentos", engine, if_exists="append", index=False)
        fields_records = []
        for doc in batch:
            fields = doc.get("detected_fields", {})
            if fields:
                fields_records.append({"path": doc.get("path"), "fields": json.dumps(fields)})
        if fields_records:
            pd.DataFrame(fields_records).to_sql("campos_detectados", engine, if_exists="append", index=False)
        self.logger.info("Se exporto el resultado a la base de datos")
        tablas = ["documentos"]
        if fields_records:
            tablas.append("campos_detectados")
        return tablas

    def _flatten_document(self, document: Dict[str, Any]) -> Dict[str, Any]:
        flattened = {
            "path": document.get("path"),
            "text": document.get("text"),
            "classification": document.get("classification"),
        }
        metadata = document.get("metadata") or {}
        for key, value in metadata.items():
            flattened[f"meta_{key}"] = value
        fields = document.get("detected_fields") or {}
        for key, value in fields.items():
            flattened[f"campo_{key}"] = value
        return flattened

    def _build_file_stem(self, document: Dict[str, Any], index: int) -> str:
        original_path = document.get("path")
        if original_path:
            stem = Path(original_path).stem
        else:
            stem = f"documento_{index}"
        sanitized = re.sub(r"[^A-Za-z0-9_-]", "_", stem)
        sanitized = sanitized.strip("_") or f"documento_{index}"
        return sanitized

    def _build_summary(self, batch: List[Dict[str, Any]], generated_files: List[Path], formatos: List[str]) -> Dict[str, Any]:
        clasificaciones: Dict[str, int] = {}
        campos_total = 0
        for doc in batch:
            label = doc.get("classification") or "sin_clasificar"
            clasificaciones[label] = clasificaciones.get(label, 0) + 1
            campos_total += len(doc.get("detected_fields") or {})
        summary = {
            "fecha": datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
            "total_documentos": len(batch),
            "formatos": formatos,
            "archivos_generados": [path.name for path in generated_files],
            "clasificaciones": clasificaciones,
            "total_campos_detectados": campos_total,
        }
        return summary

    def _write_summary(self, summary: Dict[str, Any], output_dir: Path) -> Path:
        summary_path = output_dir / "informe_proceso.txt"
        lines = [
            "Informe de procesamiento",
            f"Fecha y hora: {summary['fecha']}",
            f"Documentos procesados: {summary['total_documentos']}",
            f"Formatos generados: {', '.join(summary['formatos']) if summary['formatos'] else 'ninguno'}",
            f"Total de campos detectados: {summary['total_campos_detectados']}",
            "Clasificaciones registradas:",
        ]
        for label, cantidad in summary["clasificaciones"].items():
            lines.append(f"  {label}: {cantidad}")
        lines.append("Archivos creados:")
        for nombre in summary["archivos_generados"]:
            lines.append(f"  {nombre}")
        summary_path.write_text("\n".join(lines), encoding="utf-8")
        return summary_path

