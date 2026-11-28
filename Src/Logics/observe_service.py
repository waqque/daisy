from typing import List
from Src.Core.abstract_observer import abstract_observer
from Src.Core.event_type import event_type
from Src.Core.exceptions import argument_exception


class observe_service:
    # Сервис подписки и рассылки событий наблюдателям
    __observers: List[abstract_observer] = []

    @classmethod
    def add(cls, observer: abstract_observer) -> None:
        # Добавление наблюдателя в список подписчиков
        if not isinstance(observer, abstract_observer):
            raise argument_exception("observer", "Наблюдатель должен наследоваться от abstract_observer.")
        if observer not in cls.__observers:
            cls.__observers.append(observer)

    @classmethod
    def remove(cls, observer: abstract_observer) -> None:
        # Удаление наблюдателя из списка подписчиков
        if observer in cls.__observers:
            cls.__observers.remove(observer)

    @classmethod
    def clear(cls) -> None:
        # Очистка списка всех подписчиков
        cls.__observers.clear()

    @classmethod
    def observers(cls) -> List[abstract_observer]:
        # Получение копии списка текущих наблюдателей
        return list(cls.__observers)

    @classmethod
    def raise_event(cls, event: event_type, **params) -> None:
        # Рассылка события всем зарегистрированным наблюдателям
        if not isinstance(event, event_type):
            raise argument_exception("event", "Событие должно быть элементом event_type.")
        for observer in list(cls.__observers):
            observer.handle_event(event, dict(params))
