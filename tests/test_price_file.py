"""Тесты чтения файла цен (specs/price-file-access, tasks.md 2.1–2.4)."""

import openpyxl
import pytest

from boiler_calculator.paths import DEFAULT_PRICES_PATH
from boiler_calculator.price_file import FUELS, PriceFileError, load_prices

# Строки листа «Оборудование»: E-01 в строке 5, цена — колонка G (7).


def _copy_with(target, **cell_changes) -> "openpyxl.Workbook":
    """Копия файла цен с изменёнными ячейками «лист!координата → значение»."""
    wb = openpyxl.load_workbook(DEFAULT_PRICES_PATH)
    for address, value in cell_changes.items():
        sheet, coord = address.split("!")
        wb[sheet][coord] = value
    wb.save(target)
    wb.close()
    return target


def test_load_valid_file(price_data):
    """Валидный файл: 25 позиций E-01–E-25 и 11 опций O-01–O-11 (tasks.md 2.1)."""
    assert sorted(price_data.equipment) == [f"E-{i:02d}" for i in range(1, 26)]
    assert sorted(price_data.options) == [f"O-{i:02d}" for i in range(1, 12)]
    assert price_data.equipment["E-15"].base_price == 313000
    assert price_data.equipment["E-12"].unit == "на 1 МВт"
    assert price_data.options["O-01"].label == "Узел учёта тепла"


def test_composition_parsed(price_data):
    """Состав опций разобран по грамматике design.md (решение 8)."""
    assert price_data.options["O-01"].composition == (("E-15", False),)
    assert price_data.options["O-04"].composition == (
        ("E-12", True), ("E-09", False), ("E-10", False),
    )
    assert price_data.options["O-05"].composition == (("E-13", False), ("E-10", False))


def test_visibility_parsed(price_data):
    """Правила видимости по топливу (specs/parameter-input)."""
    assert price_data.options["O-01"].visibility == FUELS
    assert price_data.options["O-09"].visibility == ("газ",)
    assert price_data.options["O-10"].visibility == ("газ",)
    assert price_data.options["O-11"].visibility == ("дизель",)


def test_missing_options_sheet(tmp_path):
    """Файл без листа «Опции» → ошибка (specs/price-file-access)."""
    wb = openpyxl.load_workbook(DEFAULT_PRICES_PATH)
    del wb["Опции"]
    target = tmp_path / "no_options.xlsx"
    wb.save(target)
    wb.close()
    with pytest.raises(PriceFileError, match="«Опции»"):
        load_prices(target)


def test_non_numeric_price(tmp_path):
    """Нечисловая цена → ошибка с указанием позиции, без подмены нулём."""
    target = _copy_with(tmp_path / "bad_price.xlsx", **{"Оборудование!G5": "abc"})
    with pytest.raises(PriceFileError, match="E-01"):
        load_prices(target)


def test_missing_calibration_sheet_ok(tmp_path):
    """Справочные листы «Калибровка»/«О файле» не блокируют загрузку."""
    wb = openpyxl.load_workbook(DEFAULT_PRICES_PATH)
    del wb["Калибровка"]
    del wb["О файле"]
    target = tmp_path / "no_aux.xlsx"
    wb.save(target)
    wb.close()
    data = load_prices(target)
    assert sorted(data.equipment)[0] == "E-01"


def test_missing_header(tmp_path):
    """Отсутствие обязательной колонки → ошибка со списком колонок."""
    target = _copy_with(tmp_path / "bad_header.xlsx", **{"Оборудование!G4": "Цена"})
    with pytest.raises(PriceFileError, match="Базовая цена"):
        load_prices(target)


def test_unknown_composition_position(tmp_path):
    """Состав опции со ссылкой на неизвестную позицию → ошибка."""
    target = _copy_with(tmp_path / "bad_comp.xlsx", **{"Опции!C7": "E-99 + E-09"})
    with pytest.raises(PriceFileError, match="E-99"):
        load_prices(target)


def test_bad_visibility(tmp_path):
    """Нераспознанное правило видимости → ошибка (не молчаливый пропуск)."""
    target = _copy_with(tmp_path / "bad_vis.xlsx", **{"Опции!E4": "иногда"})
    with pytest.raises(PriceFileError, match="видимости"):
        load_prices(target)


def test_missing_file(tmp_path):
    """Отсутствующий файл → сообщение «не найден» (R-06)."""
    with pytest.raises(PriceFileError, match="не найден"):
        load_prices(tmp_path / "absent.xlsx")


def test_corrupted_file(tmp_path):
    """Повреждённый файл → сообщение о невозможности чтения (R-06)."""
    target = tmp_path / "corrupted.xlsx"
    target.write_bytes(b"this is not an xlsx file")
    with pytest.raises(PriceFileError, match="повреждён"):
        load_prices(target)


def test_file_unchanged_after_load(prices_hash_before, prices_hash_after):
    """Файл цен побайтово не изменяется при загрузке (tasks.md 2.4, AGENTS.md 5)."""
    assert prices_hash_before == prices_hash_after
