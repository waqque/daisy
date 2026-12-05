from typing import Optional
from Src.Core.abstract_manager import abstract_manager
from Src.Core.abstract_model import base_model
from Src.Core.exceptions import argument_exception, operation_exception
from Src.Core.event_type import event_type, log_level
from Src.Logics.observe_service import observe_service
from Src.Logics.settings_manager import settings_manager
from Src.Models.nomenclature_group_model import nomenclature_group_model
from Src.Models.nomenclature_model import nomenclature_model
from Src.Models.organization_model import organization_model
from Src.Models.range_model import range_model
from Src.Models.recipe_model import recipe_model
from Src.Models.settings_model import settings_model
from Src.Models.storage_model import storage_model
from Src.Models.transaction_model import transaction_model


class storage_manager(abstract_manager):
    # Хранилище сущностей с контролем бизнес-уникальности по имени и поддержкой первичного наполнения

    __allowed_types = {
        "ranges": range_model,
        "groups": nomenclature_group_model,
        "nomenclatures": nomenclature_model,
        "storages": storage_model,
        "organizations": organization_model,
        "recipes": recipe_model,
        "transactions": transaction_model,
    }

    @staticmethod
    def transaction_key() -> str:
        # Ключ коллекции складских транзакций
        return "transactions"

    def __new__(cls):
        # Хранилище работает как синглтон
        if not hasattr(cls, "instance"):
            cls.instance = super(storage_manager, cls).__new__(cls)
            cls.instance.__init_state()
        return cls.instance

    def __init__(self) -> None:
        # Не сбрасываем состояние повторно при каждом вызове storage_manager()
        pass

    def __init_state(self) -> None:
        super().__init__()
        self._version: int = 0
        self.__data: dict = {key: [] for key in self.__allowed_types}

    @property
    def version(self) -> int:
        # Счетчик изменений хранилища, по которому сервис понимает, когда перестроить индексы
        return self._version

    def notify_change(self) -> None:
        # Обновляем версию хранилища, когда состав вложенных моделей изменился
        self._version += 1

    def clear(self) -> None:
        # Очищаем все коллекции и сбрасываем флаг загрузки
        self.__data = {key: [] for key in self.__allowed_types}
        self._is_loaded = False
        self._version += 1

    def build(self) -> bool:
        # Запускаем наполнение, если данные еще не загружены
        if not self._is_loaded:
            self.start()
        return True

    def start(self, settings: Optional[settings_model] = None) -> None:
        # Явный запуск хранилища с передачей или загрузкой настроек
        if settings is None:
            manager = settings_manager()
            if not manager.is_loaded:
                manager.load()
            settings = manager.settings

        if settings is not None and settings.is_first_start:
            self.init_data(settings)
        else:
            self._is_loaded = True

    def add_entity(self, key: str, entity: base_model) -> None:
        # Добавление элемента с проверкой типа коллекции и бизнес-уникальности
        if key not in self.__allowed_types:
            raise argument_exception("key", f"Неизвестная коллекция данных: {key}")

        expected_type = self.__allowed_types[key]
        if not isinstance(entity, expected_type):
            raise argument_exception(
                "entity",
                f"Элемент коллекции '{key}' должен иметь тип {expected_type.__name__}, получен {type(entity).__name__}.",
            )

        # Бизнес-правило "1 блюдо - 1 техкарта"
        if key == "recipes" and hasattr(entity, "dish"):
            for item in self.__data[key]:
                if hasattr(item, "dish") and item.dish == entity.dish:
                    raise operation_exception(
                        f"Технологическая карта для блюда '{entity.dish.name}' уже существует."
                    )

        if key == self.transaction_key():
            for item in self.__data[key]:
                if item.unique_code == entity.unique_code or item.id == entity.id:
                    raise operation_exception(
                        f"Транзакция с кодом '{entity.unique_code}' уже существует в хранилище."
                    )
        else:
            for item in self.__data[key]:
                if item.unique_code == entity.unique_code or item.name.strip().lower() == entity.name.strip().lower():
                    raise operation_exception(
                        f"Элемент с наименованием '{entity.name}' уже существует в коллекции '{key}'."
                    )

        self.__data[key].append(entity)
        self._version += 1

        if key == self.transaction_key() and isinstance(entity, transaction_model):
            self._notify_warehouse_operation("add_transaction", entity)

    def _notify_warehouse_operation(self, operation: str, tx: transaction_model) -> None:
        # Оповещение наблюдателей о складской операции
        direction = "приход" if tx.value > 0 else "расход"
        observe_service.raise_event(
            event_type.STORAGE_OPERATION,
            level=log_level.INFO,
            source=type(self).__name__,
            operation=operation,
            message=f"{direction}: склад '{tx.storage.name}', '{tx.nomenclature.name}' ({tx.value} {tx.range.name})",
        )

    def convert(self, data: dict) -> None:
        # Заполнение хранилища из словаря доменных сущностей
        if not isinstance(data, dict):
            raise argument_exception(
                "data", "Входные данные должны быть словарем (dict)."
            )

        for key, items in data.items():
            if key in self.__allowed_types and isinstance(items, list):
                for item in items:
                    self.add_entity(key, item)

        self._is_loaded = True

    def load(self, file_name: str = "") -> bool:
        # Инициализация хранилища с загрузкой настроек из файла (Liskov Substitution Principle)
        manager = settings_manager()
        manager.load(file_name)
        self.start(manager.settings)
        return self._is_loaded

    def init_data(self, settings: Optional[settings_model] = None) -> None:
        # Формирование первичных данных (делегирование seeder в соответствии с SRP)
        from Src.Logics.storage_seeder import storage_seeder

        seeder = storage_seeder()
        seeder.seed(self, settings)


    @property
    def data(self) -> dict:
        # Получение копии словаря данных для защиты от несанкционированной модификации
        return {k: list(v) for k, v in self.__data.items()}

    @property
    def ranges(self) -> list:
        # Копия списка единиц измерения
        return list(self.__data["ranges"])

    @property
    def groups(self) -> list:
        # Копия списка групп номенклатуры
        return list(self.__data["groups"])

    @property
    def nomenclatures(self) -> list:
        # Копия списка номенклатуры
        return list(self.__data["nomenclatures"])

    @property
    def storages(self) -> list:
        # Копия списка складов
        return list(self.__data["storages"])

    @property
    def organizations(self) -> list:
        # Копия списка организаций
        return list(self.__data["organizations"])

    @property
    def recipes(self) -> list:
        # Копия списка технологических карт (рецептов)
        return list(self.__data["recipes"])

    @property
    def transactions(self) -> list:
        return list(self.__data[self.transaction_key()])

    @property
    def allowed_types(self) -> dict:
        # Копия реестра поддерживаемых типов коллекций и моделей
        return dict(self.__allowed_types)

    def remove_entity(self, key: str, entity: base_model) -> None:
        # Удаление элемента из указанной коллекции хранилища
        if key not in self.__allowed_types:
            raise argument_exception("key", f"Неизвестная коллекция данных: {key}")
        if entity not in self.__data[key]:
            raise operation_exception(f"Элемент '{entity.name}' отсутствует в коллекции '{key}'.")
        self.__data[key].remove(entity)
        self._version += 1
        if key == self.transaction_key() and isinstance(entity, transaction_model):
            self._notify_warehouse_operation("remove_transaction", entity)

    def replace_entity(self, key: str, old_entity: base_model, new_entity: base_model) -> None:
        # Замена существующего элемента в коллекции
        if key not in self.__allowed_types:
            raise argument_exception("key", f"Неизвестная коллекция данных: {key}")
        idx = self.__data[key].index(old_entity)
        self.__data[key][idx] = new_entity
        self._version += 1
        if key == self.transaction_key() and isinstance(new_entity, transaction_model):
            self._notify_warehouse_operation("update_transaction", new_entity)