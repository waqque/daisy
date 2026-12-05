from enum import Enum
from Src.Core.exceptions import argument_exception


class log_level(Enum):
    # Уровни детализации логирования
    DEBUG = "DEBUG"
    INFO = "INFO"
    WARNING = "WARNING"
    ERROR = "ERROR"

    @property
    def severity(self) -> int:
        # Числовой приоритет уровня по порядку в перечислении
        return list(type(self)).index(self)

    def allows(self, level: "log_level") -> bool:
        # Проверка прохождения минимального порога логирования
        return level.severity >= self.severity

    @classmethod
    def from_value(cls, value: object) -> "log_level":
        # Динамическое приведение строки или enum к log_level
        if isinstance(value, cls):
            return value
        if isinstance(value, str):
            norm = value.strip().upper()
            if norm in cls.__members__:
                return cls.__members__[norm]
        allowed = ", ".join(cls.__members__.keys())
        raise argument_exception("log_level", f"Уровень логирования должен быть одним из: {allowed}.")


class event_type(Enum):
    # Типы наблюдаемых событий системы
    BEFORE_DELETE = "BEFORE_DELETE"
    DELETE_ENTITY = "DELETE_ENTITY"
    CRUD_CREATE = "CRUD_CREATE"
    CRUD_READ = "CRUD_READ"
    CRUD_UPDATE = "CRUD_UPDATE"
    CRUD_DELETE = "CRUD_DELETE"
    STORAGE_OPERATION = "STORAGE_OPERATION"
    WEB_CALL = "WEB_CALL"
    SETTINGS_CHANGE = "SETTINGS_CHANGE"
    ERROR = "ERROR"

    @property
    def is_log_event(self) -> bool:
        # Определяет, предназначено ли событие для записи в журнал логов
        return self not in (event_type.BEFORE_DELETE, event_type.DELETE_ENTITY)
