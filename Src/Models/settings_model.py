from typing import Any, Callable, Optional, Union
from Src.Core.event_type import log_level
from Src.Core.exceptions import argument_exception
from Src.Dtos.report_type_dto import report_type_enum
from Src.Models.organization_model import organization_model


class settings_model:
    # Модель настроек приложения с параметрами организации, отчетов и логирования
    DEFAULT_LOG_LEVEL: log_level = log_level.DEBUG
    DEFAULT_LOG_FILE: str = "Logs/system_log.txt"

    __organization: Optional[organization_model] = None
    __is_first_start: bool = True
    __response_format: report_type_enum = report_type_enum.TXT
    __log_level: log_level = DEFAULT_LOG_LEVEL
    __log_file: str = DEFAULT_LOG_FILE
    __initialized: bool = False
    __on_change: Optional[Callable[[str, Any, Any], None]] = None

    def __init__(
        self,
        on_change: Optional[Callable[[str, Any, Any], None]] = None,
    ) -> None:
        # Инициализация настроек значениями по умолчанию
        self.__initialized = False
        self.__on_change = None
        if on_change is not None:
            self.set_change_handler(on_change)
        self.__organization = organization_model.create(
            name="ООО Ромашка",
            inn="7701234567",
            bic="044525225",
            account="40702810938000012345",
            ownership_form="ООО",
        )
        self.__is_first_start = True
        self.__response_format = report_type_enum.TXT
        self.__log_level = self.DEFAULT_LOG_LEVEL
        self.__log_file = self.DEFAULT_LOG_FILE
        self.__initialized = True

    def set_change_handler(
        self, handler: Optional[Callable[[str, Any, Any], None]]
    ) -> None:
        # Установка обработчика изменений параметров
        if handler is not None and not callable(handler):
            raise argument_exception(
                "handler", "Обработчик изменений должен быть вызываемым объектом или None."
            )
        self.__on_change = handler

    def _notify_change(self, param: str, old_val: Any, new_val: Any) -> None:
        # Уведомление подписчика при изменении параметра настроек
        if not self.__initialized or old_val == new_val or self.__on_change is None:
            return
        old_s = old_val.name if hasattr(old_val, "name") else str(old_val)
        new_s = new_val.name if hasattr(new_val, "name") else str(new_val)
        self.__on_change(param, old_s, new_s)

    @property
    def organization(self) -> Optional[organization_model]:
        # Получение связанного объекта организации
        return self.__organization

    @organization.setter
    def organization(self, value: organization_model) -> None:
        # Установка организации с проверкой типа
        if not isinstance(value, organization_model):
            raise argument_exception("organization", "Организация должна быть экземпляром organization_model.")
        old_val = self.__organization.name if self.__organization else None
        self.__organization = value
        self._notify_change("organization", old_val, value.name)

    @property
    def is_first_start(self) -> bool:
        # Флаг первого запуска системы
        return self.__is_first_start

    @is_first_start.setter
    def is_first_start(self, value: bool) -> None:
        # Валидация булевого флага первого запуска
        if not isinstance(value, bool):
            raise argument_exception("is_first_start", "Флаг первого запуска должен быть типа bool.")
        old_val = self.__is_first_start
        self.__is_first_start = value
        self._notify_change("is_first_start", old_val, value)

    @property
    def response_format(self) -> report_type_enum:
        # Формат ответа по умолчанию
        return self.__response_format

    @response_format.setter
    def response_format(self, value: Union[report_type_enum, str]) -> None:
        # Динамическая валидация формата ответа по перечислению report_type_enum
        old_val = self.__response_format
        if isinstance(value, report_type_enum):
            self.__response_format = value
            self._notify_change("response_format", old_val, value)
            return
        if isinstance(value, str):
            val_upper = value.strip().upper()
            if val_upper in report_type_enum.__members__:
                new_val = report_type_enum.__members__[val_upper]
                self.__response_format = new_val
                self._notify_change("response_format", old_val, new_val)
                return
        allowed = ", ".join(report_type_enum.__members__.keys())
        raise argument_exception("response_format", f"Формат ответа должен быть одним из: {allowed}.")

    @property
    def log_level(self) -> log_level:
        # Минимальный уровень логирования
        return self.__log_level

    @log_level.setter
    def log_level(self, value: Union[log_level, str]) -> None:
        # Установка уровня логирования
        old_val = self.__log_level
        new_val = log_level.from_value(value)
        self.__log_level = new_val
        self._notify_change("log_level", old_val, new_val)

    @property
    def log_file(self) -> str:
        # Путь к файлу журнала логирования
        return self.__log_file

    @log_file.setter
    def log_file(self, value: str) -> None:
        # Валидация и установка пути к файлу журнала
        if not isinstance(value, str) or not value.strip():
            raise argument_exception("log_file", "Путь к файлу логов должен быть непустой строкой.")
        old_val = self.__log_file
        self.__log_file = value.strip()
        self._notify_change("log_file", old_val, self.__log_file)

    @property
    def name(self) -> str:
        # Наименование организации из настроек
        return self.__organization.name if self.__organization is not None else ""

    @name.setter
    def name(self, value: str) -> None:
        # Установка наименования организации в настройках
        old_val = self.name
        self.__organization.name = value
        self._notify_change("name", old_val, self.name)

    @property
    def inn(self) -> str:
        # ИНН организации из настроек
        return self.__organization.inn if self.__organization is not None else ""

    @inn.setter
    def inn(self, value: str) -> None:
        # Установка ИНН организации в настройках
        old_val = self.inn
        self.__organization.inn = value
        self._notify_change("inn", old_val, self.inn)

    @property
    def bic(self) -> str:
        # БИК банка организации из настроек
        return self.__organization.bic if self.__organization is not None else ""

    @bic.setter
    def bic(self, value: str) -> None:
        # Установка БИК банка организации в настройках
        old_val = self.bic
        self.__organization.bic = value
        self._notify_change("bic", old_val, self.bic)

    @property
    def account(self) -> str:
        # Расчетный счет организации из настроек
        return self.__organization.account if self.__organization is not None else ""

    @account.setter
    def account(self, value: str) -> None:
        # Установка расчетного счета организации в настройках
        old_val = self.account
        self.__organization.account = value
        self._notify_change("account", old_val, self.account)

    @property
    def ownership_form(self) -> str:
        # Форма собственности организации из настроек
        return self.__organization.ownership_form if self.__organization is not None else ""

    @ownership_form.setter
    def ownership_form(self, value: str) -> None:
        # Установка формы собственности организации в настройках
        old_val = self.ownership_form
        self.__organization.ownership_form = value
        self._notify_change("ownership_form", old_val, self.ownership_form)
