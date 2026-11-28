import json
import os
from typing import Optional
from Src.Core.abstract_manager import abstract_manager
from Src.Core.abstract_model import base_model
from Src.Core.event_type import event_type, log_level
from Src.Core.exceptions import argument_exception, operation_exception
from Src.Logics.deserialize_factory import deserialize_factory
from Src.Logics.observe_service import observe_service
from Src.Models.settings_model import settings_model


class settings_manager(abstract_manager):
    # Менеджер настроек приложения (Singleton) с логированием изменений через Наблюдатель
    __default_file_name: str = "settings.json"

    def __new__(cls):
        # Обеспечение единственного экземпляра менеджера настроек в памяти
        if not hasattr(cls, "instance"):
            cls.instance = super(settings_manager, cls).__new__(cls)
            cls.instance.__init_state()
        return cls.instance

    def __init_state(self) -> None:
        # Инициализация состояния экземпляра
        super().__init__()
        self.__settings: Optional[settings_model] = None
        self._is_loaded: bool = False

    def __init__(self) -> None:
        # Защита от повторной инициализации при получении экземпляра Singleton
        pass

    def load(self, file_name: str = "") -> bool:
        # Чтение и загрузка данных конфигурации из файла
        if not isinstance(file_name, str):
            raise argument_exception("file_name", "Имя файла должно быть строковым значением.")

        if file_name == "":
            base_dir = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
            inner_file_name = os.path.join(base_dir, self.__default_file_name)
        else:
            self._load_validator(file_name)
            inner_file_name = file_name.strip()

        try:
            with open(inner_file_name, "r", encoding="utf-8") as file:
                data = json.load(file)
                self.convert(data)
                self._is_loaded = True
                observe_service.raise_event(
                    event_type.SETTINGS_CHANGE,
                    level=log_level.INFO,
                    source=type(self).__name__,
                    operation="load",
                    message=f"Загружены настройки из '{os.path.basename(inner_file_name)}'",
                )
                return True
        except FileNotFoundError as ex:
            raise argument_exception("file_name", f"Файл настроек '{inner_file_name}' не найден.") from ex
        except argument_exception:
            raise
        except Exception as ex:
            raise operation_exception(f"Ошибка обработки файла: {str(ex)}") from ex

    def _load_validator(self, file_name: str) -> None:
        # Валидация входного параметра пути к файлу
        if not isinstance(file_name, str):
            raise argument_exception("file_name", "Имя файла должно быть строковым значением.")
        if not file_name.strip():
            raise argument_exception("file_name", "Имя файла не может быть пустым.")

    @staticmethod
    def _on_setting_changed(param: str, old_val: str, new_val: str) -> None:
        # Публикация события об изменении параметра настроек в observe_service
        observe_service.raise_event(
            event_type.SETTINGS_CHANGE,
            level=log_level.INFO,
            source=settings_model.__name__,
            operation=f"set_{param}",
            message=f"Параметр '{param}': '{old_val}' -> '{new_val}'",
        )

    def convert(self, data: dict) -> None:
        # Десериализация словаря настроек в модель settings_model через фабрику
        if not isinstance(data, dict):
            raise argument_exception("data", "Данные настроек должны передаваться в виде словаря (dict).")

        self.__settings = deserialize_factory().deserialize(data, target_type=settings_model)
        self.__settings.set_change_handler(self._on_setting_changed)
        self._is_loaded = True

    def update_settings(self, data: dict) -> settings_model:
        # Динамическое обновление указанных параметров настроек
        if not isinstance(data, dict) or not data:
            raise argument_exception("data", "Параметры обновления должны быть непустым словарем.")

        if self.__settings is None:
            self.load()

        for key in data:
            prop = getattr(settings_model, key, None)
            current_val = getattr(self.__settings, key, None)
            if not isinstance(prop, property) or prop.fset is None or isinstance(current_val, base_model):
                raise argument_exception("data", f"Неподдерживаемый параметр настроек: {key}.")

        for key, value in data.items():
            setattr(self.__settings, key, value)

        return self.__settings

    @property
    def settings(self) -> Optional[settings_model]:
        # Доступ к текущему объекту настроек
        return self.__settings
