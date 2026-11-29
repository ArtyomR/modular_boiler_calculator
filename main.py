"""Точка входа приложения (используется сборкой PyInstaller, tasks.md 5.1).

Режим ``--selfcheck`` — проверка сборки без интерфейса: приложение загружает
файл цен из каталога установки и завершается с кодом 0 (успех) или 1.
"""

import sys

from boiler_calculator.paths import DEFAULT_PRICES_PATH
from boiler_calculator.price_file import PriceFileError, load_prices
from boiler_calculator.ui import main


def _report(message: str) -> None:
    """Вывод результата самопроверки; в windowed-сборке stdout может отсутствовать."""
    out = getattr(sys, "stdout", None)
    if out is not None:
        try:
            out.write(message + "\n")
        except (OSError, ValueError):
            pass


def selfcheck() -> int:
    """Загрузить файл цен из каталога установки (tasks.md 5.1/5.2)."""
    try:
        data = load_prices(DEFAULT_PRICES_PATH)
    except PriceFileError as exc:
        _report(f"FAIL: {exc}")
        return 1
    _report(
        f"OK: {len(data.equipment)} позиций, {len(data.options)} опций "
        f"({DEFAULT_PRICES_PATH})"
    )
    return 0


if __name__ == "__main__":
    if "--selfcheck" in sys.argv:
        sys.exit(selfcheck())
    main()
