"""Общие фикстуры тестов."""

import hashlib
from pathlib import Path

import pytest

from boiler_calculator.paths import DEFAULT_PRICES_PATH
from boiler_calculator.price_file import PriceData, load_prices


def file_hash(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


@pytest.fixture(scope="session")
def price_data() -> PriceData:
    """Реальный демонстрационный файл цен (только чтение)."""
    return load_prices(DEFAULT_PRICES_PATH)


@pytest.fixture(scope="session")
def prices_hash_before() -> str:
    return file_hash(DEFAULT_PRICES_PATH)


@pytest.fixture(scope="session")
def prices_hash_after(price_data: PriceData, prices_hash_before: str) -> str:
    """Контрольная сумма файла цен после загрузки (tasks.md 2.4)."""
    del price_data
    return file_hash(DEFAULT_PRICES_PATH)
