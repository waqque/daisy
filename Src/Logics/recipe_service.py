from typing import List, Optional, Set
from Src.Core.abstract_observer import abstract_observer
from Src.Core.event_type import event_type, log_level
from Src.Core.exceptions import argument_exception
from Src.Logics.observe_service import observe_service
from Src.Logics.storage_manager import storage_manager
from Src.Models.nomenclature_model import nomenclature_model
from Src.Models.recipe_model import recipe_model


class recipe_service(abstract_observer):
    # Сервис-наблюдатель для очистки состава рецептов при удалении номенклатуры
    __storage: storage_manager

    def __new__(cls, storage: Optional[storage_manager] = None):
        if not hasattr(cls, "instance"):
            cls.instance = super(recipe_service, cls).__new__(cls)
            cls.instance.__storage = storage if storage is not None else storage_manager()
            observe_service.add(cls.instance)
        elif storage is not None:
            cls.instance.storage = storage
        return cls.instance

    def __init__(self, storage: Optional[storage_manager] = None) -> None:
        pass

    @property
    def storage(self) -> storage_manager:
        return self.__storage

    @storage.setter
    def storage(self, value: storage_manager) -> None:
        if not isinstance(value, storage_manager):
            raise argument_exception("storage", "Хранилище должно быть экземпляром storage_manager.")
        self.__storage = value

    def _log(self, evt: event_type, message: str, level: log_level = log_level.INFO) -> None:
        observe_service.raise_event(
            evt,
            level=level,
            source=type(self).__name__,
            operation="clean_recipes",
            message=message,
        )

    @classmethod
    def _is_recipe_dish(cls, recipe: recipe_model, nomenclature: nomenclature_model) -> bool:
        # Проверяем, не является ли номенклатура самим готовым блюдом техкарты
        if recipe.dish == nomenclature:
            return True
        for row in recipe.rows:
            if row.nested_recipe is not None and cls._is_recipe_dish(row.nested_recipe, nomenclature):
                return True
        return False

    @classmethod
    def _collect_recipe(cls, recipe: recipe_model, result: List[recipe_model], seen: Set[str]) -> None:
        if recipe.id in seen:
            return
        seen.add(recipe.id)
        result.append(recipe)
        for row in recipe.rows:
            if row.nested_recipe is not None:
                cls._collect_recipe(row.nested_recipe, result, seen)

    @classmethod
    def _all_recipes(cls, storage: storage_manager) -> List[recipe_model]:
        # Собираем все техкарты хранилища, включая вложенные полуфабрикаты
        result: List[recipe_model] = []
        seen: Set[str] = set()
        for item in storage.recipes:
            if isinstance(item, recipe_model):
                cls._collect_recipe(item, result, seen)
        return result

    @staticmethod
    def _remove_from_recipe(recipe: recipe_model, nomenclature: nomenclature_model) -> int:
        removed = 0
        for row in recipe.rows:
            if row.nomenclature == nomenclature:
                recipe.delete_row(row)
                removed += 1
        return removed

    def clean_recipes(
        self,
        nomenclature: nomenclature_model,
        storage: Optional[storage_manager] = None,
    ) -> int:
        # Удаляем номенклатуру из состава каждого рецепта и фиксируем операцию в логе
        if not isinstance(nomenclature, nomenclature_model):
            raise argument_exception("nomenclature", "Ожидался объект nomenclature_model.")

        target = storage if isinstance(storage, storage_manager) else self.__storage
        updated = 0

        for recipe in self._all_recipes(target):
            if self._remove_from_recipe(recipe, nomenclature) > 0:
                updated += 1
                self._log(
                    event_type.CRUD_UPDATE,
                    f"Удалена номенклатура '{nomenclature.name}' из состава рецепта '{recipe.name}'",
                )

        if updated > 0:
            target.notify_change()
        else:
            self._log(
                event_type.CRUD_READ,
                f"Номенклатура '{nomenclature.name}' в составе рецептов не найдена",
                log_level.DEBUG,
            )

        return updated

    def _allow_ingredient_deletion(
        self,
        nomenclature: nomenclature_model,
        dependencies: list,
        resolved: set,
    ) -> None:
        for dep in dependencies:
            if isinstance(dep, recipe_model) and not self._is_recipe_dish(dep, nomenclature):
                resolved.add(dep)

    def handle_event(self, event: event_type, params: dict) -> None:
        entity = params.get("entity")
        if not isinstance(entity, nomenclature_model):
            return

        if event == event_type.BEFORE_DELETE:
            deps = params.get("dependencies", [])
            resolved = params.get("resolved")
            if isinstance(resolved, set):
                self._allow_ingredient_deletion(entity, deps, resolved)
        elif event == event_type.DELETE_ENTITY:
            self.clean_recipes(entity, params.get("storage"))
