from abc import ABC, abstractmethod
from Src.Core.event_type import event_type


class abstract_observer(ABC):
    # Абстрактный наблюдатель

    @abstractmethod
    def handle_event(self, event: event_type, params: dict) -> None:
        # Обработка поступившего события системы
        pass
