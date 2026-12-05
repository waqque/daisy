import pytest
from main import api, storage
from Src.Core.exceptions import argument_exception, operation_exception
from Src.Logics.log_service import log_service
from Src.Logics.observe_service import observe_service
from Src.Logics.recipe_service import recipe_service
from Src.Logics.settings_manager import settings_manager
from Src.Logics.storage_manager import storage_manager
from Src.Logics.storage_service import storage_service
from Src.Models.nomenclature_group_model import nomenclature_group_model
from Src.Models.nomenclature_model import nomenclature_model
from Src.Models.range_model import range_model
from Src.Models.recipe_model import recipe_model
from Src.Models.recipe_row_model import recipe_row_model


def _pick_row_from_recipe(recipe: recipe_model, tx_nom_ids: set, has_tx: bool):
    for row in recipe.rows:
        if (row.nomenclature.id in tx_nom_ids) == has_tx:
            return row
    return None


def _find_recipe_ingredient(manager: storage_manager, has_tx: bool = False):
    # Находим в хранилище рецепт и строку ингредиента с наличием или отсутствием складских движений
    tx_nom_ids = {tx.nomenclature.id for tx in manager.transactions}
    for recipe in manager.recipes:
        row = _pick_row_from_recipe(recipe, tx_nom_ids, has_tx)
        if row is not None:
            return recipe, row
    raise AssertionError("Подходящий ингредиент рецепта в тестовом хранилище не найден")


# Проверка удаления номенклатуры из состава рецепта через наблюдатель с записью в лог.
def test_success_delete_nomenclature_cleans_recipe_and_logs():
    # Подготовка
    manager = storage_manager()
    manager.init_data()
    settings_manager().load()
    logger = log_service()
    logger.clear()
    srv = storage_service(manager)

    recipe, target_row = _find_recipe_ingredient(manager, has_tx=False)
    target_nom = target_row.nomenclature
    rows_before = len(recipe.rows)
    gross_before = recipe.gross_weight
    net_before = recipe.net_weight

    # Действие
    srv.delete_entity("nomenclatures", target_nom.id)

    # Проверка
    assert srv.get_by_code("nomenclatures", target_nom.id) is None
    assert len(recipe.rows) == rows_before - 1
    assert all(row.nomenclature != target_nom for row in recipe.rows)
    assert recipe.gross_weight == gross_before - target_row.gross_weight
    assert recipe.net_weight == net_before - target_row.net_weight

    cleanup_logs = [
        rec for rec in logger.records
        if rec["source"] == "recipe_service" and rec["operation"] == "clean_recipes"
    ]
    assert len(cleanup_logs) == 1
    assert target_nom.name in cleanup_logs[0]["message"]
    assert recipe.name in cleanup_logs[0]["message"]


# Проверка очистки нескольких рецептов и вложенного полуфабриката.
def test_success_recipe_service_cleans_nested_and_multiple_recipes():
    # Подготовка
    manager = storage_manager()
    manager.clear()
    settings_manager().load()
    log_service().clear()

    gram = range_model.create_gram("грамм")
    pcs = range_model("шт", 1.0)
    group = nomenclature_group_model.create("Кухня")

    vanilla = nomenclature_model.create("Ванилин", "Ванилин кристаллический", group, gram)
    cream = nomenclature_model.create("Сметана", "Сметана 20%", group, gram)
    water = nomenclature_model.create("Вода", "Вода питьевая", group, gram)
    sauce_dish = nomenclature_model.create("Соус сметанный п/ф", "Соус сметанный сладкий", group, gram)
    syrniki_dish = nomenclature_model.create("Сырники", "Сырники со сметаной", group, pcs)
    mors_dish = nomenclature_model.create("Морс", "Морс домашний", group, pcs)

    sauce_recipe = recipe_model.create(
        name="Соус сметанный",
        dish=sauce_dish,
        rows=[
            recipe_row_model.create(cream, 80.0, 80.0),
            recipe_row_model.create(vanilla, 2.0, 2.0),
        ],
    )
    syrniki_recipe = recipe_model.create(
        name="Сырники со сметаной",
        dish=syrniki_dish,
        rows=[
            recipe_row_model.create(sauce_dish, nested_recipe=sauce_recipe),
            recipe_row_model.create(vanilla, 1.0, 1.0),
        ],
    )
    mors_recipe = recipe_model.create(
        name="Морс домашний",
        dish=mors_dish,
        rows=[recipe_row_model.create(water, 250.0, 250.0)],
    )
    manager.convert(
        {
            "ranges": [gram, pcs],
            "groups": [group],
            "nomenclatures": [vanilla, cream, water, sauce_dish, syrniki_dish, mors_dish],
            "recipes": [sauce_recipe, syrniki_recipe, mors_recipe],
        }
    )
    srv = storage_service(manager)

    # Действие
    srv.delete_entity("nomenclatures", vanilla.id)

    # Проверка
    assert all(r.nomenclature != vanilla for r in sauce_recipe.rows)
    assert all(r.nomenclature != vanilla for r in syrniki_recipe.rows)
    assert len(mors_recipe.rows) == 1
    assert sauce_recipe.gross_weight == 80.0
    assert syrniki_recipe.gross_weight == 80.0


# Проверка запрета удаления номенклатуры со складскими транзакциями без изменения рецепта.
def test_error_delete_nomenclature_with_transactions_preserves_recipe():
    # Подготовка
    manager = storage_manager()
    manager.init_data()
    srv = storage_service(manager)

    recipe, locked_row = _find_recipe_ingredient(manager, has_tx=True)
    locked_nom = locked_row.nomenclature
    rows_before = len(recipe.rows)

    # Действие и проверка
    with pytest.raises(operation_exception):
        srv.delete_entity("nomenclatures", locked_nom.id)

    assert len(recipe.rows) == rows_before
    assert any(row.nomenclature == locked_nom for row in recipe.rows)


# Проверка запрета удаления номенклатуры, которая является готовым блюдом рецепта.
def test_error_delete_nomenclature_used_as_recipe_dish():
    # Подготовка
    manager = storage_manager()
    manager.init_data()
    srv = storage_service(manager)
    dish_nom = manager.recipes[0].dish

    # Действие и проверка
    with pytest.raises(operation_exception):
        srv.delete_entity("nomenclatures", dish_nom.id)


# Проверка отписки recipe_service и валидации некорректных параметров.
def test_error_delete_blocked_when_recipe_service_unsubscribed():
    # Подготовка
    manager = storage_manager()
    manager.init_data()
    observer = recipe_service(manager)
    observe_service.remove(observer)
    srv = storage_service(manager)

    _, target_row = _find_recipe_ingredient(manager, has_tx=False)
    target_nom = target_row.nomenclature

    # Действие и проверка
    assert recipe_service() is observer
    assert observer not in observe_service.observers()

    with pytest.raises(operation_exception):
        srv.delete_entity("nomenclatures", target_nom.id)

    with pytest.raises(argument_exception):
        observer.clean_recipes("invalid")

    with pytest.raises(argument_exception):
        recipe_service("invalid")


# Интеграционный тест: получение рецептов, удаление номенклатуры, повторное получение и /api/logs.
def test_success_api_recipe_cleanup_flow():
    # Подготовка
    storage.init_data()
    settings_manager().load()
    log_service().clear()
    api.app.config["TESTING"] = True
    _, target_row = _find_recipe_ingredient(storage, has_tx=False)
    target_id = target_row.nomenclature.id
    target_name = target_row.nomenclature.name

    # Действие и проверка
    with api.app.test_client() as client:
        resp_before = client.get("/api/entities/recipes")
        assert resp_before.status_code == 200
        rows_before = resp_before.get_json()[0]["rows"]

        resp_del = client.delete(f"/api/entities/nomenclatures/{target_id}")
        assert resp_del.status_code == 200

        resp_after = client.get("/api/entities/recipes")
        rows_after = resp_after.get_json()[0]["rows"]
        assert len(rows_after) == len(rows_before) - 1
        assert all(r["nomenclature"]["id"] != target_id for r in rows_after)

        logs = client.get("/api/logs").get_json()
        assert any(
            entry["source"] == "recipe_service" and target_name in entry["message"]
            for entry in logs
        )
