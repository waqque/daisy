import datetime
import os
from pathlib import Path
from typing import Dict, List, Optional, TYPE_CHECKING
from Src.Core.abstract_observer import abstract_observer
from Src.Core.event_type import event_type, log_level
from Src.Logics.observe_service import observe_service

if TYPE_CHECKING:
    from Src.Models.settings_model import settings_model


class log_service(abstract_observer):
    # Сервис логирования событий в файл с фильтрацией по уровню из настроек
    _DATE_FORMAT: str = "%Y-%m-%d %H:%M:%S"
    _DEFAULT_SOURCE: str = "system"
    _DEFAULT_OPERATION: str = "unknown"
    _PROJECT_ROOT: Path = Path(__file__).resolve().parents[2]

    __records: List[Dict[str, str]]
    __log_file_override: Optional[str]

    def __new__(cls):
        # Реализация Singleton и первичная регистрация наблюдателя
        if not hasattr(cls, "instance"):
            cls.instance = super(log_service, cls).__new__(cls)
            cls.instance.__records = []
            cls.instance.__log_file_override = None
            observe_service.add(cls.instance)
        return cls.instance

    def __init__(self) -> None:
        # Защита от повторной инициализации экземпляра Singleton
        pass

    @property
    def records(self) -> List[Dict[str, str]]:
        # Копия накопленных записей журнала в памяти
        return list(self.__records)

    @property
    def log_file_override(self) -> Optional[str]:
        # Переопределенный путь к файлу логов (используется в тестах)
        return self.__log_file_override

    @log_file_override.setter
    def log_file_override(self, value: Optional[str]) -> None:
        # Установка переопределенного пути к файлу логов
        self.__log_file_override = value

    def clear(self) -> None:
        # Очистка накопленных в памяти записей журнала
        self.__records.clear()

    def _get_settings(self) -> Optional["settings_model"]:
        # Получение текущих настроек приложения для чтения уровня и пути логирования
        from Src.Logics.settings_manager import settings_manager

        manager = settings_manager()
        if not manager.is_loaded:
            try:
                manager.load()
            except Exception:
                return None
        return manager.settings

    def _resolve_file_path(self, raw_path: str) -> Optional[str]:
        # Приведение относительного пути файла логов к абсолютному относительно корня проекта
        if not raw_path or not raw_path.strip():
            return None
        path = Path(raw_path.strip())
        if path.is_absolute():
            return str(path)
        return str(self._PROJECT_ROOT / path)

    def handle_event(self, event: event_type, params: dict) -> None:
        # Обработка события от observe_service: фильтрация по уровню и запись в память и файл
        if not event.is_log_event:
            return

        settings = self._get_settings()
        min_level = settings.log_level if settings is not None else log_level.DEBUG
        level = log_level.from_value(params.get("level", log_level.INFO))

        if not min_level.allows(level):
            return

        timestamp = datetime.datetime.now().strftime(self._DATE_FORMAT)
        source = str(params.get("source", self._DEFAULT_SOURCE))
        operation = str(params.get("operation", self._DEFAULT_OPERATION))
        message = str(params.get("message", ""))

        entry = {
            "timestamp": timestamp,
            "level": level.value,
            "event_type": event.value,
            "source": source,
            "operation": operation,
            "message": message,
        }
        self.__records.append(entry)

        target_raw = self.__log_file_override if self.__log_file_override is not None else (
            settings.log_file if settings is not None else ""
        )
        file_path = self._resolve_file_path(target_raw)
        if file_path:
            parent = os.path.dirname(file_path)
            if parent:
                os.makedirs(parent, exist_ok=True)
            line = f"[{timestamp}] [{level.value}] [{event.value}] {source}.{operation} - {message}\n"
            with open(file_path, "a", encoding="utf-8") as f:
                f.write(line)
