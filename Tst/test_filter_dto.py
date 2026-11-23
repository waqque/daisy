import datetime
import pytest
from Src.Core.exceptions import argument_exception
from Src.Dtos.filter_dto import filter_dto, filter_item_dto
from Src.Dtos.filter_type_enum import filter_type_enum
from Src.Logics.convert_factory import convert_factory
from Src.Logics.deserialize_factory import deserialize_factory


def test_filter_type_enum_values():
    assert filter_type_enum.EQUALS.value == "EQUALS"
    assert filter_type_enum.LIKE.value == "LIKE"


def test_filter_type_enum_from_value():
    assert filter_type_enum.from_value("EQUALS") == filter_type_enum.EQUALS
    assert filter_type_enum.from_value("equals") == filter_type_enum.EQUALS
    assert filter_type_enum.from_value("EQ") == filter_type_enum.EQUALS
    assert filter_type_enum.from_value("LIKE") == filter_type_enum.LIKE
    assert filter_type_enum.from_value("like") == filter_type_enum.LIKE
    assert filter_type_enum.from_value("contains") == filter_type_enum.LIKE
    assert filter_type_enum.from_value(filter_type_enum.LIKE) == filter_type_enum.LIKE

    with pytest.raises(argument_exception):
        filter_type_enum.from_value("unknown")


def test_filter_item_dto_creation_and_properties():
    item = filter_item_dto("name", filter_type_enum.LIKE, "Сахар")
    assert item.field_name == "name"
    assert item.filter_type == filter_type_enum.LIKE
    assert item.value == "Сахар"


def test_filter_item_dto_convert_and_deserialize():
    # Проверяем сериализацию и десериализацию элемента фильтра через общие фабрики
    orig = filter_item_dto("name", "like", "мука")
    d = convert_factory().convert(orig)
    assert d == {"field_name": "name", "filter_type": "LIKE", "value": "мука"}

    restored = deserialize_factory().deserialize(d, target_type=filter_item_dto)
    assert isinstance(restored, filter_item_dto)
    assert restored.field_name == "name"
    assert restored.filter_type == filter_type_enum.LIKE
    assert restored.value == "мука"


def test_filter_dto_creation_and_add():
    dto = filter_dto()
    dto.domain_type = "nomenclatures"
    dto.add("name", filter_type_enum.LIKE, "Сахар")
    dto.add("unique_code", filter_type_enum.EQUALS, "abc")

    assert dto.domain_type == "nomenclatures"
    assert len(dto.filters) == 2
    assert len(dto) == 2
    assert [f.field_name for f in dto] == ["name", "unique_code"]


def test_filter_dto_deserialize_with_filters_list():
    # Десериализация filter_dto со списком вложенных filter_item_dto
    data = {
        "domain_type": "ranges",
        "filters": [
            {"field_name": "name", "filter_type": "EQUALS", "value": "кг"},
            {"field_name": "unique_code", "filter_type": "LIKE", "value": "001"},
        ],
    }
    dto = deserialize_factory().deserialize(data, target_type=filter_dto)
    assert isinstance(dto, filter_dto)
    assert dto.domain_type == "ranges"
    assert len(dto.filters) == 2
    assert dto.filters[0].field_name == "name"
    assert dto.filters[0].value == "кг"
    assert dto.filters[1].field_name == "unique_code"
    assert dto.filters[1].filter_type == filter_type_enum.LIKE


def test_filter_dto_deserialize_with_shorthand_fields():
    # Десериализация короткого фильтра по полям name и unique_code
    data = {"name": "Блинчики", "filter_type": "LIKE"}
    dto = deserialize_factory().deserialize(data, target_type=filter_dto)
    assert len(dto.filters) == 1
    assert dto.filters[0].field_name == "name"
    assert dto.filters[0].filter_type == filter_type_enum.LIKE
    assert dto.filters[0].value == "Блинчики"

    code_dto = deserialize_factory().deserialize(
        {"unique_code": "code-123", "filter_type": "EQUALS"},
        target_type=filter_dto,
    )
    assert len(code_dto.filters) == 1
    assert code_dto.filters[0].field_name == "unique_code"
    assert code_dto.filters[0].value == "code-123"


def test_filter_dto_roundtrip_serialize_deserialize():
    # Полный цикл: filter_dto -> convert_factory -> deserialize_factory
    orig = filter_dto(
        domain_type="nomenclatures",
        start_period=datetime.datetime(2026, 11, 10, 0, 0),
        end_period=datetime.datetime(2026, 11, 15, 0, 0),
    )
    orig.add("name", filter_type_enum.LIKE, "Сахар")

    serialized = convert_factory().convert(orig)
    restored = deserialize_factory().deserialize(serialized, target_type=filter_dto)

    assert restored.domain_type == "nomenclatures"
    assert restored.start_period == orig.start_period
    assert restored.end_period == orig.end_period
    assert len(restored.filters) == 1
    assert restored.filters[0].field_name == "name"
    assert restored.filters[0].filter_type == filter_type_enum.LIKE
    assert restored.filters[0].value == "Сахар"


def test_filter_dto_period_parsing():
    data = {
        "start_period": "2026-11-11T00:00:00",
        "end_period": "2026-11-15T00:00:00",
    }
    dto = deserialize_factory().deserialize(data, target_type=filter_dto)
    assert dto.start_period == datetime.datetime(2026, 11, 11, 0, 0)
    assert dto.end_period == datetime.datetime(2026, 11, 15, 0, 0)
    assert len(dto.filters) == 0


def test_filter_dto_validation_errors():
    item = filter_item_dto()
    with pytest.raises(argument_exception):
        item.field_name = 123

    dto = filter_dto()
    with pytest.raises(argument_exception):
        dto.domain_type = 456

    with pytest.raises(argument_exception):
        dto.filters = "not a list"

    with pytest.raises(argument_exception):
        dto.start_period = "not-a-date"
