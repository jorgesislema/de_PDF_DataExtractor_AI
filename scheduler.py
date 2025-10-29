from __future__ import annotations

import logging
import threading
import time
from typing import Callable

try:
    import schedule  # type: ignore[import]
except ImportError:  # pragma: no cover
    schedule = None  # type: ignore

try:
    from apscheduler.schedulers.background import BackgroundScheduler  # type: ignore[import]
except ImportError:  # pragma: no cover
    BackgroundScheduler = None  # type: ignore


class SchedulerManager:
    def __init__(self, logger: logging.Logger | None = None) -> None:
        self.logger = logger or logging.getLogger(__name__)
        self._thread: threading.Thread | None = None
        self._stop_event = threading.Event()
        self._background_scheduler = None
        if BackgroundScheduler is not None:
            self._background_scheduler = BackgroundScheduler()
            self._background_scheduler.start()
            self.logger.info("Se inicio la instancia de APScheduler")

    def schedule(self, expression: str, callback: Callable[[], None]) -> None:
        expression = expression.strip().lower()
        if self._background_scheduler is not None and self._try_schedule_cron(expression, callback):
            return
        if schedule is not None and self._try_schedule_keywords(expression, callback):
            return
        self.logger.warning("Se omitio la programacion porque no se reconocio la expresion %s", expression)

    def _try_schedule_cron(self, expression: str, callback: Callable[[], None]) -> bool:
        if not expression or " " not in expression:
            return False
        fields = expression.split()
        if len(fields) not in (5, 6):
            return False
        self._background_scheduler.add_job(callback, "cron", **self._cron_kwargs(fields))
        self.logger.info("Se registro la expresion cron %s", expression)
        return True

    def _cron_kwargs(self, fields: list[str]) -> dict[str, str]:
        if len(fields) == 5:
            minute, hour, day, month, weekday = fields
            return {
                "minute": minute,
                "hour": hour,
                "day": day,
                "month": month,
                "day_of_week": weekday,
            }
        second, minute, hour, day, month, weekday = fields
        return {
            "second": second,
            "minute": minute,
            "hour": hour,
            "day": day,
            "month": month,
            "day_of_week": weekday,
        }

    def _try_schedule_keywords(self, expression: str, callback: Callable[[], None]) -> bool:
        if schedule is None:
            return False
        if expression in {"daily", "diaria", "diario"}:
            schedule.every().day.at("09:00").do(callback)
            self.logger.info("Se registro una tarea diaria")
        elif expression in {"weekly", "semanal"}:
            schedule.every().monday.at("09:00").do(callback)
            self.logger.info("Se registro una tarea semanal")
        else:
            return False
        self._ensure_thread()
        return True

    def _ensure_thread(self) -> None:
        if self._thread and self._thread.is_alive():
            return
        self._stop_event.clear()
        self._thread = threading.Thread(target=self._loop, daemon=True)
        self._thread.start()
        self.logger.info("Se inicio el hilo interno del programador")

    def _loop(self) -> None:
        while not self._stop_event.is_set():
            if schedule is not None:
                schedule.run_pending()
            time.sleep(1)

    def shutdown(self) -> None:
        self._stop_event.set()
        if self._thread and self._thread.is_alive():
            self._thread.join(timeout=2)
        if self._background_scheduler is not None:
            self._background_scheduler.shutdown(wait=False)
        self.logger.info("Se detuvo el programador")

