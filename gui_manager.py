from __future__ import annotations

import threading
import tkinter as tk
from dataclasses import dataclass, field
from tkinter import filedialog, messagebox, ttk
from typing import Dict


@dataclass
class GUIState:
    input_dir: str
    output_dir: str
    formats: Dict[str, bool] = field(default_factory=dict)
    advanced_options: Dict[str, bool] = field(default_factory=dict)


class GUIManager:
    def __init__(self, controller, state: GUIState) -> None:
        self.controller = controller
        self.state = state
        self.root: tk.Tk | None = None
        self.progress_var = None
        self.status_var = None
        self.log_text = None
        self.log_buffer: list[str] = []
        self._processing = False
        self._progress_lock = threading.Lock()
        self._pending_messages: list[str] = []

    def run(self) -> None:
        self.root = tk.Tk()
        self.progress_var = tk.DoubleVar(master=self.root)
        self.status_var = tk.StringVar(master=self.root, value="Listo")
        self.root.title("PDF Data Extractor AI")
        self._build_layout()
        self._load_state()
        for message in self._pending_messages:
            self._append_log_ui(message)
        self._pending_messages.clear()
        self.root.protocol("WM_DELETE_WINDOW", self._on_close)
        self.root.mainloop()

    def _build_layout(self) -> None:
        assert self.root is not None
        main_frame = ttk.Frame(self.root, padding=16)
        main_frame.grid(column=0, row=0, sticky="nsew")
        self.root.columnconfigure(0, weight=1)
        self.root.rowconfigure(0, weight=1)
        for i in range(6):
            main_frame.rowconfigure(i, weight=0)
        main_frame.rowconfigure(6, weight=1)
        main_frame.columnconfigure(1, weight=1)

        ttk.Label(main_frame, text="Carpeta con PDF").grid(column=0, row=0, sticky="w", padx=(0, 8))
        self.input_entry = ttk.Entry(main_frame)
        self.input_entry.grid(column=1, row=0, sticky="ew")
        ttk.Button(main_frame, text="Seleccionar", command=self._select_input).grid(column=2, row=0)

        ttk.Label(main_frame, text="Carpeta de salida").grid(column=0, row=1, sticky="w", padx=(0, 8))
        self.output_entry = ttk.Entry(main_frame)
        self.output_entry.grid(column=1, row=1, sticky="ew")
        ttk.Button(main_frame, text="Seleccionar", command=self._select_output).grid(column=2, row=1)

        formats_frame = ttk.LabelFrame(main_frame, text="Formatos de exportacion")
        formats_frame.grid(column=0, row=2, columnspan=3, sticky="ew", pady=(12, 0))
        formats_frame.columnconfigure(0, weight=1)
        self.format_vars = {
            "excel": tk.BooleanVar(value=False),
            "csv": tk.BooleanVar(value=False),
            "database": tk.BooleanVar(value=False),
        }
        ttk.Checkbutton(formats_frame, text="Excel", variable=self.format_vars["excel"]).grid(column=0, row=0, sticky="w")
        ttk.Checkbutton(formats_frame, text="CSV", variable=self.format_vars["csv"]).grid(column=0, row=1, sticky="w")
        ttk.Checkbutton(formats_frame, text="Base de datos", variable=self.format_vars["database"]).grid(column=0, row=2, sticky="w")

        advanced_frame = ttk.LabelFrame(main_frame, text="Opciones avanzadas")
        advanced_frame.grid(column=0, row=3, columnspan=3, sticky="ew", pady=(12, 0))
        advanced_frame.columnconfigure(0, weight=1)
        self.advanced_vars = {
            "ai_field_detection": tk.BooleanVar(value=False),
            "classification": tk.BooleanVar(value=False),
            "scheduled_runs": tk.BooleanVar(value=False),
        }
        ttk.Checkbutton(advanced_frame, text="Deteccion inteligente de campos", variable=self.advanced_vars["ai_field_detection"]).grid(column=0, row=0, sticky="w")
        ttk.Checkbutton(advanced_frame, text="Clasificar por tipo de documento", variable=self.advanced_vars["classification"]).grid(column=0, row=1, sticky="w")
        ttk.Checkbutton(advanced_frame, text="Programar ejecucion automatica", variable=self.advanced_vars["scheduled_runs"]).grid(column=0, row=2, sticky="w")

        progress_frame = ttk.LabelFrame(main_frame, text="Progreso")
        progress_frame.grid(column=0, row=4, columnspan=3, sticky="ew", pady=(12, 0))
        progress_frame.columnconfigure(0, weight=1)
        ttk.Progressbar(progress_frame, variable=self.progress_var, maximum=100).grid(column=0, row=0, sticky="ew")
        ttk.Label(progress_frame, textvariable=self.status_var).grid(column=0, row=1, sticky="w")

        log_frame = ttk.LabelFrame(main_frame, text="Registro")
        log_frame.grid(column=0, row=5, columnspan=3, sticky="nsew", pady=(12, 0))
        log_frame.columnconfigure(0, weight=1)
        log_frame.rowconfigure(0, weight=1)
        self.log_text = tk.Text(log_frame, height=10, state=tk.DISABLED)
        self.log_text.grid(column=0, row=0, sticky="nsew")
        scrollbar = ttk.Scrollbar(log_frame, command=self.log_text.yview)
        scrollbar.grid(column=1, row=0, sticky="ns")
        self.log_text.configure(yscrollcommand=scrollbar.set)

        button_frame = ttk.Frame(main_frame)
        button_frame.grid(column=0, row=6, columnspan=3, sticky="ew", pady=(12, 0))
        button_frame.columnconfigure(0, weight=1)
        button_frame.columnconfigure(1, weight=1)
        button_frame.columnconfigure(2, weight=1)
        ttk.Button(button_frame, text="Iniciar extraccion", command=self._on_start).grid(column=0, row=0, sticky="ew", padx=(0, 8))
        ttk.Button(button_frame, text="Programar ejecucion", command=self._on_schedule).grid(column=1, row=0, sticky="ew", padx=4)
        ttk.Button(button_frame, text="Detener proceso", command=self._on_stop).grid(column=2, row=0, sticky="ew", padx=(8, 0))

    def _load_state(self) -> None:
        self.input_entry.insert(0, self.state.input_dir)
        self.output_entry.insert(0, self.state.output_dir)
        for name, var in self.format_vars.items():
            var.set(self.state.formats.get(name, False))
        for name, var in self.advanced_vars.items():
            var.set(self.state.advanced_options.get(name, False))

    def _select_input(self) -> None:
        directory = filedialog.askdirectory(initialdir=self.state.input_dir)
        if directory:
            self.input_entry.delete(0, tk.END)
            self.input_entry.insert(0, directory)

    def _select_output(self) -> None:
        directory = filedialog.askdirectory(initialdir=self.state.output_dir)
        if directory:
            self.output_entry.delete(0, tk.END)
            self.output_entry.insert(0, directory)

    def _on_start(self) -> None:
        if self._processing:
            messagebox.showinfo("Proceso activo", "El procesamiento ya estaba en ejecucion")
            return
        state = self._collect_state()
        self.controller.request_processing(state)

    def _on_schedule(self) -> None:
        state = self._collect_state()
        expression = self._ask_schedule()
        if expression:
            self.controller.schedule_processing(state, expression)
            self.append_log(f"Se programo la expresion {expression}")

    def _ask_schedule(self) -> str | None:
        popup = tk.Toplevel(self.root)
        popup.title("Programar ejecucion")
        ttk.Label(popup, text="Ingrese expresion cron o palabra clave diaria/semanal").grid(column=0, row=0, padx=8, pady=8)
        entry = ttk.Entry(popup, width=40)
        entry.grid(column=0, row=1, padx=8, pady=8)
        result: dict[str, str | None] = {"value": None}

        def confirm() -> None:
            result["value"] = entry.get().strip()
            popup.destroy()

        ttk.Button(popup, text="Aceptar", command=confirm).grid(column=0, row=2, padx=8, pady=(0, 8))
        popup.transient(self.root)
        popup.grab_set()
        self.root.wait_window(popup)
        return result["value"] or None

    def _on_stop(self) -> None:
        if not self._processing:
            messagebox.showinfo("Proceso detenido", "No habia procesamiento en ejecucion")
            return
        self.controller.stop_processing()

    def _on_close(self) -> None:
        if self._processing:
            if not messagebox.askyesno("Cerrar", "El procesamiento seguia en ejecucion. Desea cerrar?"):
                return
            self.controller.stop_processing()
        self.controller.scheduler.shutdown()
        if self.root is not None:
            self.root.destroy()

    def _collect_state(self) -> GUIState:
        return GUIState(
            input_dir=self.input_entry.get().strip(),
            output_dir=self.output_entry.get().strip(),
            formats={name: var.get() for name, var in self.format_vars.items()},
            advanced_options={name: var.get() for name, var in self.advanced_vars.items()},
        )

    def set_processing(self, value: bool) -> None:
        self._processing = value
        self._dispatch(self._apply_processing_state, value)

    def update_progress(self, current: int, total: int, label: str) -> None:
        with self._progress_lock:
            if total <= 0:
                percentage = 0
            else:
                percentage = current * 100 / total
        self._dispatch(self._apply_progress, percentage, current, total, label)

    def append_log(self, message: str) -> None:
        self.log_buffer.append(message)
        self.log_buffer = self.log_buffer[-500:]
        if self.root is None:
            self._pending_messages.append(message)
        else:
            self._dispatch(self._append_log_ui, message)

    def _dispatch(self, func, *args) -> None:
        if self.root is None:
            return
        if threading.current_thread() is threading.main_thread():
            func(*args)
        else:
            self.root.after(0, lambda: func(*args))

    def _apply_processing_state(self, value: bool) -> None:
        if self.status_var is None:
            return
        state_text = "Procesando" if value else "Listo"
        self.status_var.set(state_text)

    def _apply_progress(self, percentage: float, current: int, total: int, label: str) -> None:
        if self.progress_var is None or self.status_var is None:
            return
        self.progress_var.set(percentage)
        self.status_var.set(f"Procesando {label} ({current}/{total})")

    def _append_log_ui(self, message: str) -> None:
        if self.log_text is None:
            return
        self.log_text.configure(state=tk.NORMAL)
        self.log_text.insert(tk.END, message + "\n")
        self.log_text.configure(state=tk.DISABLED)
        self.log_text.see(tk.END)

