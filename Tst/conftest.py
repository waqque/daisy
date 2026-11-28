import pytest
from Src.Logics.log_service import log_service
from Src.Logics.observe_service import observe_service


@pytest.fixture(autouse=True)
def isolate_log_file(tmp_path):
    # Изоляция файла логов во время прогона тестов
    logger = log_service()
    logger.log_file_override = str(tmp_path / "test_log.txt")
    yield
    logger.log_file_override = None
    observe_service.clear()
    observe_service.add(logger)
