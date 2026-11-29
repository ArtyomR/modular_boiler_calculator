"""Пути приложения.

Константа пути файла цен по умолчанию (tasks.md 1.3): ``data/prices_demo.xlsx``
от корня установки. Кандидаты в порядке приоритета:

1. каталог исполняемого файла (при установке установщиком данные лежат рядом
   с exe — design.md, решение 10);
2. каталог бандла PyInstaller (``sys._MEIPASS`` / ``_internal`` в onedir-сборке),
   когда файл включён в дистрибутив через ``--add-data``;
3. каталог проекта (родитель пакета ``boiler_calculator``) при запуске из исходников.
"""

import sys
from pathlib import Path

PRICES_RELATIVE = Path("data") / "prices_demo.xlsx"


def _candidates() -> list[Path]:
    result: list[Path] = []
    if getattr(sys, "frozen", False):  # PyInstaller
        result.append(Path(sys.executable).resolve().parent / PRICES_RELATIVE)
        bundle_dir = getattr(sys, "_MEIPASS", None)
        if bundle_dir:
            result.append(Path(bundle_dir) / PRICES_RELATIVE)
    result.append(Path(__file__).resolve().parents[1] / PRICES_RELATIVE)
    return result


def _resolve_default_prices_path() -> Path:
    for candidate in _candidates():
        if candidate.is_file():
            return candidate
    return _candidates()[0]  # не найден — вернём первый путь для понятной ошибки


DEFAULT_PRICES_PATH = _resolve_default_prices_path()
