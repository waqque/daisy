import pytest
from Src.Logics.log_service import log_service
from Src.Logics.observe_service import observe_service
from Src.Logics.recipe_service import recipe_service


@pytest.fixture(autouse=True)
def isolate_log_file(tmp_path):
    # Изоляция файла логов во время прогона тестов
    logger = log_service()
    logger.log_file_override = str(tmp_path / "test_log.txt")
    yield
    logger.log_file_override = None


@pytest.fixture(autouse=True)
def restore_default_observers():
    # Восстановление базовых наблюдателей между тестами
    default_observers = (log_service(), recipe_service())
    for obs in default_observers:
        observe_service.add(obs)
    yield
    observe_service.clear()
    for obs in default_observers:
        observe_service.add(obs)
