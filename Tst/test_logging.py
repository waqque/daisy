import datetime
import json
import pytest
from main import api, storage
from Src.Core.abstract_observer import abstract_observer
from Src.Core.event_type import event_type, log_level
from Src.Core.exceptions import argument_exception
from Src.Logics.log_service import log_service
from Src.Logics.observe_service import observe_service
from Src.Logics.osv_service import osv_service
from Src.Logics.settings_manager import settings_manager
from Src.Logics.storage_service import storage_service
from Src.Models.transaction_model import transaction_model


class spy_observer(abstract_observer):
    # Тестовый наблюдатель для проверки рассылки событий

    def __init__(self) -> None:
        self.events = []

    def handle_event(self, event: event_type, params: dict) -> None:
        self.events.append((event, params))


# Проверка подписки, оповещения и отписки в observe_service.
def test_success_observe_service_subscribe_and_notify():
    # Подготовка
    spy = spy_observer()
    observe_service.add(spy)

    # Действие
    observe_service.raise_event(event_type.CRUD_CREATE, source="test", operation="create", message="ok")
    observe_service.remove(spy)
    observe_service.raise_event(event_type.CRUD_DELETE, source="test", operation="delete", message="skip")

    # Проверка
    assert len(spy.events) == 1
    assert spy.events[0][0] == event_type.CRUD_CREATE


# Проверка валидации некорректного наблюдателя и уровня логирования.
def test_error_observer_and_log_level_validation():
    with pytest.raises(argument_exception):
        observe_service.add("not_observer")
    with pytest.raises(argument_exception):
        log_level.from_value("UNKNOWN")


# Проверка фильтрации по уровню и записи лога в файл из настроек.
def test_success_log_service_level_filter_and_file_write(tmp_path):
    # Подготовка
    log_path = tmp_path / "audit.txt"
    manager = settings_manager()
    manager.load()
    manager.settings.log_level = log_level.WARNING
    logger = log_service()
    logger.log_file_override = str(log_path)
    logger.clear()

    # Действие
    observe_service.raise_event(event_type.CRUD_READ, level=log_level.DEBUG, source="storage", operation="read", message="skip")
    observe_service.raise_event(event_type.ERROR, level=log_level.ERROR, source="storage", operation="delete", message="fail")

    # Проверка
    assert len(logger.records) == 1
    assert log_path.exists()
    content = log_path.read_text(encoding="utf-8")
    assert "[ERROR] [ERROR] storage.delete - fail" in content


# Проверка логирования CRUD-операций, складских операций и настроек.
def test_success_logging_crud_warehouse_and_settings():
    # Подготовка
    storage.init_data()
    manager = settings_manager()
    manager.load()
    logger = log_service()
    logger.clear()
    srv = storage_service(storage)

    # Действие: CRUD
    created = srv.create_entity("storages", {"name": "Тестовый склад лога"})
    srv.get_entity("storages", created.id)
    srv.update_entity("storages", created.id, {"name": "Тестовый склад лога 2", "id": created.id})
    srv.delete_entity("storages", created.id)

    # Действие: Складские операции (приход и ОСВ)
    tx = transaction_model.create(
        storage.storages[0],
        storage.nomenclatures[0],
        storage.ranges[1],
        10.0,
        datetime.datetime(2026, 11, 25, 10, 0),
    )
    storage.add_entity(storage.transaction_key(), tx)
    osv_service(storage).build_osv()

    # Действие: Изменение настроек
    manager.settings.response_format = "CSV"

    # Проверка
    types = {r["event_type"] for r in logger.records}
    assert {"CRUD_CREATE", "CRUD_READ", "CRUD_UPDATE", "CRUD_DELETE", "STORAGE_OPERATION", "SETTINGS_CHANGE"} <= types


# Интеграционный тест: Web API вызовы, CRUD, ОСВ, настройки и GET /api/logs
def test_success_api_logging_all_categories():
    # Подготовка
    storage.init_data()
    settings_manager().load()
    log_service().clear()
    api.app.config["TESTING"] = True

    # Действие
    with api.app.test_client() as client:
        r_create = client.post("/api/entities/storages", data=json.dumps({"name": "Web склад"}), content_type="application/json")
        assert r_create.status_code == 201
        st_id = r_create.get_json()["id"]
        assert client.put(f"/api/entities/storages/{st_id}", data=json.dumps({"name": "Web склад 2", "id": st_id}), content_type="application/json").status_code == 200
        assert client.delete(f"/api/entities/storages/{st_id}").status_code == 200
        assert client.post("/api/reports/osv", data=json.dumps({}), content_type="application/json").status_code == 200
        assert client.put("/api/settings", data=json.dumps({"response_format": "HTML"}), content_type="application/json").status_code == 200

        resp_logs = client.get("/api/logs")
        assert resp_logs.status_code == 200
        types = {row["event_type"] for row in resp_logs.get_json()}

        resp_filtered = client.get("/api/logs?event_type=SETTINGS_CHANGE")
        assert resp_filtered.status_code == 200
        assert len(resp_filtered.get_json()) >= 1

    # Проверка
    assert {"CRUD_CREATE", "CRUD_UPDATE", "CRUD_DELETE", "STORAGE_OPERATION", "SETTINGS_CHANGE", "WEB_CALL"} <= types


# Проверка, что повторное обращение к Singleton log_service не восстанавливает удаленную подписку.
def test_log_service_singleton_preserves_subscription_state():
    # Подготовка
    logger = log_service()
    observe_service.remove(logger)

    # Действие
    second_ref = log_service()

    # Проверка
    assert second_ref is logger
    assert logger not in observe_service.observers()

