"""Проверка константы пути файла цен (tasks.md 1.3)."""

from boiler_calculator.paths import DEFAULT_PRICES_PATH


def test_default_prices_path_points_to_demo_file():
    """Путь по умолчанию — data/prices_demo.xlsx от корня, файл существует."""
    assert DEFAULT_PRICES_PATH.name == "prices_demo.xlsx"
    assert DEFAULT_PRICES_PATH.parent.name == "data"
    assert DEFAULT_PRICES_PATH.is_file()
