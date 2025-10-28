import json
import logging
import threading
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, Dict, List, Optional

from gui_manager import GUIManager, GUIState
from pdf_reader import PDFContent, PDFReader
from ai_field_detector import AIFieldDetector
from classifier import DocumentClassifier
from data_cleaner import DataCleaner
from exporter import ExportCoordinator
from scheduler import SchedulerManager


@dataclass
class ProcessingContext:
    source_dir: Path
    output_dir: Path
    temp_dir: Path
    log_dir: Path
    formats: List[str]
    enable_ai: bool
    enable_classifier: bool
    enable_scheduler: bool
    database_cfg: Dict[str, Any]


class ApplicationController:
    def __init__(self, base_path: Path) -> None:
        self.base_path = base_path
        self.config_path = base_path / "config.json"
        self.logger = logging.getLogger("pdf_data_extractor_ai")
        self.logger.setLevel(logging.INFO)
        self._ensure_logging()
        self.config = self._load_config()
        self.context = self._build_context()
        self.reader = PDFReader(temp_dir=self.context.temp_dir, logger=self.logger)
        self.ai_detector = AIFieldDetector(enabled=self.context.enable_ai, logger=self.logger)
        self.classifier = DocumentClassifier(enabled=self.context.enable_classifier, logger=self.logger)
        self.cleaner = DataCleaner(logger=self.logger)
        self.exporter = ExportCoordinator(logger=self.logger)
        self.scheduler = SchedulerManager(logger=self.logger)
        self.gui = GUIManager(controller=self, state=self._build_gui_state())
        self._background_thread: Optional[threading.Thread] = None
        self._stop_event = threading.Event()

    def _ensure_logging(self) -> None:
        log_dir = self.base_path / "logs"
        log_dir.mkdir(parents=True, exist_ok=True)
        log_path = log_dir / "runtime.log"
        handler = logging.FileHandler(log_path, encoding="utf-8")
        formatter = logging.Formatter("%(asctime)s [%(levelname)s] %(message)s")
        handler.setFormatter(formatter)
        if not self.logger.handlers:
            self.logger.addHandler(handler)
        self.logger.info("Se configuro el logger y se preparo la salida de logs")

    def _load_config(self) -> Dict[str, Any]:
        if not self.config_path.exists():
            self.logger.warning("No se encontro config.json, se cargo una configuracion por defecto")
            return {}
        with self.config_path.open("r", encoding="utf-8") as cfg_file:
            data = json.load(cfg_file)
        self.logger.info("Se cargo la configuracion desde config.json")
        return data

    def _build_context(self) -> ProcessingContext:
        source_dir = self.base_path / self.config.get("input_dir", "input")
        output_dir = self.base_path / self.config.get("output_dir", "output")
        temp_dir = self.base_path / self.config.get("temp_dir", "temp")
        log_dir = self.base_path / self.config.get("log_dir", "logs")
        for directory in (source_dir, output_dir, temp_dir, log_dir):
            directory.mkdir(parents=True, exist_ok=True)
        formats = self.config.get("enabled_formats", ["excel", "csv"])
        advanced_cfg = self.config.get("advanced_options", {})
        ctx = ProcessingContext(
            source_dir=source_dir,
            output_dir=output_dir,
            temp_dir=temp_dir,
            log_dir=log_dir,
            formats=formats,
            enable_ai=advanced_cfg.get("ai_field_detection", False),
            enable_classifier=advanced_cfg.get("classification", False),
            enable_scheduler=advanced_cfg.get("scheduled_runs", False),
            database_cfg=self.config.get("database", {}),
        )
        self.logger.info("Se construyo el contexto de procesamiento")
        return ctx

    def _build_gui_state(self) -> GUIState:
        gui_state = GUIState(
            input_dir=str(self.context.source_dir),
            output_dir=str(self.context.output_dir),
            formats={fmt: fmt in self.context.formats for fmt in ("excel", "csv", "database")},
            advanced_options={
                "ai_field_detection": self.context.enable_ai,
                "classification": self.context.enable_classifier,
                "scheduled_runs": self.context.enable_scheduler,
            },
        )
        self.logger.info("Se preparo el estado inicial de la GUI")
        return gui_state

    def start(self) -> None:
        self.logger.info("Se inicio la interfaz grafica")
        self.gui.run()

    def request_processing(self, state: GUIState) -> None:
        if self._background_thread and self._background_thread.is_alive():
            self.logger.warning("Se rechazo un nuevo proceso porque otro seguia en ejecucion")
            return
        self._stop_event.clear()
        self.context = self._context_from_gui_state(state)
        self._background_thread = threading.Thread(target=self._process_documents_safe, daemon=True)
        self._background_thread.start()
        self.logger.info("Se lanzo el hilo de procesamiento en segundo plano")

    def stop_processing(self) -> None:
        self._stop_event.set()
        self.logger.info("Se recibio la orden de detener el procesamiento")

    def schedule_processing(self, state: GUIState, schedule_expression: str) -> None:
        self.context = self._context_from_gui_state(state)
        if not self.context.enable_scheduler:
            self.logger.warning("Se ignoro la programacion porque la opcion estaba deshabilitada")
            return
        self.scheduler.schedule(expression=schedule_expression, callback=lambda: self._process_documents_safe_from_scheduler(state))
        self.logger.info("Se configuro una tarea programada")

    def _context_from_gui_state(self, state: GUIState) -> ProcessingContext:
        formats = [name for name, enabled in state.formats.items() if enabled]
        ctx = ProcessingContext(
            source_dir=Path(state.input_dir),
            output_dir=Path(state.output_dir),
            temp_dir=self.context.temp_dir,
            log_dir=self.context.log_dir,
            formats=formats,
            enable_ai=state.advanced_options.get("ai_field_detection", False),
            enable_classifier=state.advanced_options.get("classification", False),
            enable_scheduler=state.advanced_options.get("scheduled_runs", False),
            database_cfg=self.context.database_cfg,
        )
        self.logger.info("Se actualizo el contexto con los datos de la GUI")
        return ctx

    def _process_documents_safe_from_scheduler(self, state: GUIState) -> None:
        self.logger.info("Se ejecuto el procesamiento desde el programador")
        self.context = self._context_from_gui_state(state)
        self._process_documents_safe()

    def _process_documents_safe(self) -> None:
        try:
            self.gui.set_processing(True)
            self._process_documents()
        except Exception as exc:  # pylint: disable=broad-except
            self.logger.exception("Se produjo un error no controlado: %s", exc)
            self.gui.append_log(f"Error: {exc}")
        finally:
            self.gui.set_processing(False)
            self.logger.info("Se finalizo el procesamiento")

    def _process_documents(self) -> None:
        self.logger.info("Se inicio la lectura de PDFs")
        documents = self.reader.scan_directory(self.context.source_dir)
        if not documents:
            self.gui.append_log("No se encontraron archivos PDF para procesar")
            self.logger.info("No se hallaron PDFs en la carpeta")
            return
        processed_batches = []
        total = len(documents)
        for index, content in enumerate(documents, start=1):
            if self._stop_event.is_set():
                self.logger.info("Se detuvo el procesamiento por solicitud del usuario")
                self.gui.append_log("Procesamiento detenido por el usuario")
                break
            self.gui.update_progress(index, total, content.path.name)
            enriched = self._enrich_document(content)
            cleaned = self.cleaner.clean_document(enriched)
            processed_batches.append(cleaned)
            self.gui.append_log(f"Documento procesado: {content.path.name}")
        if processed_batches:
            report_path = self.exporter.export_batch(processed_batches, self.context)
            self.gui.append_log("Se exportaron los resultados")
            if report_path is not None:
                self.gui.append_log(f"Se genero el informe {report_path.name}")

    def _enrich_document(self, content: PDFContent) -> Dict[str, Any]:
        data: Dict[str, Any] = {
            "path": str(content.path),
            "text": content.text,
            "tables": content.tables,
            "metadata": content.metadata,
        }
        if self.context.enable_ai:
            fields = self.ai_detector.detect_fields(content.text, content.tables)
            data["detected_fields"] = fields
            self.logger.info("Se agregaron campos detectados por IA a %s", content.path.name)
        if self.context.enable_classifier:
            label = self.classifier.classify(content.text, fields=data.get("detected_fields"))
            data["classification"] = label
            self.logger.info("Se asigno la etiqueta %s a %s", label, content.path.name)
        return data


def main() -> None:
    base_path = Path(__file__).resolve().parent
    controller = ApplicationController(base_path=base_path)
    controller.start()


if __name__ == "__main__":
    main()
