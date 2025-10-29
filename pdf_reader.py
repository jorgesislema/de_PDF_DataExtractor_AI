from __future__ import annotations

import logging
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, Dict, Iterable, List

try:
    import pdfplumber
except ImportError:  # pragma: no cover
    pdfplumber = None  # type: ignore

try:
    from PyPDF2 import PdfReader as PyPDFReader
except ImportError:  # pragma: no cover
    PyPDFReader = None  # type: ignore

try:
    import camelot
except ImportError:  # pragma: no cover
    camelot = None  # type: ignore

try:
    from pdf2image import convert_from_path  # type: ignore[import]
except ImportError:  # pragma: no cover
    convert_from_path = None  # type: ignore

try:
    import pytesseract  # type: ignore[import]
except ImportError:  # pragma: no cover
    pytesseract = None  # type: ignore

import re


@dataclass
class PDFContent:
    path: Path
    text: str
    tables: List[Any] = field(default_factory=list)
    metadata: Dict[str, Any] = field(default_factory=dict)


class PDFReader:
    def __init__(self, temp_dir: Path, logger: logging.Logger | None = None) -> None:
        self.temp_dir = temp_dir
        self.logger = logger or logging.getLogger(__name__)

    def scan_directory(self, directory: Path) -> List[PDFContent]:
        pdf_files = sorted(p for p in directory.rglob("*.pdf") if p.is_file())
        results: List[PDFContent] = []
        for pdf_path in pdf_files:
            try:
                content = self._process_pdf(pdf_path)
                results.append(content)
                self.logger.info("Se analizo el PDF %s", pdf_path.name)
            except Exception as exc:  # pylint: disable=broad-except
                self.logger.exception("Se omitio %s por error: %s", pdf_path, exc)
        return results

    def _process_pdf(self, path: Path) -> PDFContent:
        text, metadata = self._extract_text_and_metadata(path)
        tables = self._extract_tables(path)
        text = self._normalize_text(text)
        metadata["is_scanned"] = self._is_probably_scanned(text)
        return PDFContent(path=path, text=text, tables=tables, metadata=metadata)

    def _extract_text_and_metadata(self, path: Path) -> tuple[str, Dict[str, Any]]:
        if pdfplumber is not None:
            with pdfplumber.open(str(path)) as pdf:
                pages_text = [page.extract_text() or "" for page in pdf.pages]
                text = "\n".join(pages_text)
                metadata = dict(pdf.metadata or {})
                if text.strip():
                    metadata["extraction_method"] = "pdfplumber"
                    self.logger.info("Se extrajo el texto de %s con pdfplumber", path.name)
                    return text, metadata
                self.logger.info("Se intento pdfplumber en %s pero no se encontro texto", path.name)
        if PyPDFReader is not None:
            reader = PyPDFReader(str(path))
            pages_text = [page.extract_text() or "" for page in reader.pages]
            metadata = dict(reader.metadata or {})
            text = "\n".join(pages_text)
            if text.strip():
                metadata.setdefault("extraction_method", "pypdf2")
                self.logger.info("Se extrajo el texto de %s con PyPDF2", path.name)
                return text, metadata
            self.logger.info("Se intento PyPDF2 en %s pero no se encontro texto", path.name)
        text = self._extract_text_via_ocr(path)
        metadata = {"extraction_method": "ocr"}
        return text, metadata

    def _extract_tables(self, path: Path) -> List[Any]:
        if camelot is None:
            return []
        try:
            tables = camelot.read_pdf(str(path), pages="all")
            return [table.df for table in tables]
        except Exception as exc:  # pylint: disable=broad-except
            self.logger.warning("Se omiti la extraccion de tablas en %s por error: %s", path.name, exc)
            return []

    def _normalize_text(self, text: str) -> str:
        cleaned = text.replace("\r", " ")
        cleaned = re.sub(r"\s+", " ", cleaned)
        return cleaned.strip()

    def _is_probably_scanned(self, text: str) -> bool:
        return len(text.strip()) < 40

    def _extract_text_via_ocr(self, path: Path) -> str:
        if convert_from_path is None or pytesseract is None:
            self.logger.warning("Se omitio OCR en %s por dependencias faltantes", path.name)
            return ""
        try:
            images = convert_from_path(
                str(path),
                output_folder=str(self.temp_dir),
                fmt="png",
                dpi=200,
                thread_count=1,
                use_pdftocairo=True,
            )
        except Exception as exc:  # pylint: disable=broad-except
            self.logger.warning("Se omitio OCR en %s por error al convertir a imagen: %s", path.name, exc)
            return ""
        text_fragments: List[str] = []
        for index, image in enumerate(images, start=1):
            try:
                page_text = pytesseract.image_to_string(image)
                text_fragments.append(page_text)
                self.logger.info("Se proceso OCR pagina %s de %s", index, path.name)
            except Exception as exc:  # pylint: disable=broad-except
                self.logger.warning("Se omitio una pagina OCR en %s por error: %s", path.name, exc)
        return "\n".join(text_fragments)

