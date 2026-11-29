"""Чтение и валидация демонстрационного Excel-файла цен (specs/price-file-access).

Структура файла — спецификация Этапа 0 (docs/analysis/price-file-spec.md, раздел 2):
- лист «Оборудование» — заголовки в строке 4, данные со строки 5;
- лист «Опции» — заголовки в строке 3, данные со строки 4;
- листы «Калибровка» и «О файле» — справочные, расчёт не блокируют.

Файл используется только на чтение (AGENTS.md раздел 5); формулы в нём
отсутствуют — все значения статичны (установлено при изучении файла).
"""

from __future__ import annotations

import re
from dataclasses import dataclass
from pathlib import Path

from openpyxl import load_workbook
from openpyxl.utils import get_column_letter

from .paths import DEFAULT_PRICES_PATH

# Типы топлива из ТЗ (FR-05); видимость опций в файле задаётся этими же словами.
FUELS: tuple[str, ...] = ("газ", "дизель", "электричество")

EQUIPMENT_SHEET = "Оборудование"
OPTIONS_SHEET = "Опции"
EQUIPMENT_HEADER_ROW = 4
OPTIONS_HEADER_ROW = 3

REQUIRED_EQ_HEADERS = ("ID", "Наименование", "Привязка", "Базовая цена (демо), ₽")
REQUIRED_OPT_HEADERS = (
    "ID опции",
    "Формулировка (скриншот S3)",
    "Позиции состава",
    "Правило тарификации",
    "Видимость",
)

# Грамматика колонки «Позиции состава» (design.md, решение 8):
# позиции перечисляются через «+»; суффикс «× М» — масштабирование на М = P/1000.
_TOKEN_RE = re.compile(r"^(?P<id>E-\d+)\s*(?P<scaled>×\s*[Мм])?$")
_VISIBILITY_RE = re.compile(r"«\s*(?P<fuel>[^»]+?)\s*»")


class PriceFileError(Exception):
    """Ошибка структуры, отсутствия или повреждения файла цен (R-06, NFR-05)."""


@dataclass(frozen=True)
class EquipmentItem:
    """Позиция листа «Оборудование»."""

    item_id: str
    name: str
    unit: str  # привязка: «шт.», «комплект», «на 1 МВт», …
    base_price: int  # базовая цена (демо), ₽ без НДС


@dataclass(frozen=True)
class OptionDef:
    """Опция листа «Опции»: состав позиций и правила применения."""

    option_id: str
    label: str
    rule: str
    composition: tuple[tuple[str, bool], ...]  # (ID позиции, масштабируется по мощности)
    visibility: tuple[str, ...]  # подмножество FUELS

    def is_visible(self, fuel: str) -> bool:
        return fuel in self.visibility


@dataclass(frozen=True)
class PriceData:
    equipment: dict[str, EquipmentItem]
    options: dict[str, OptionDef]
    source_path: Path


def _as_text(value: object) -> str:
    return str(value).strip() if value is not None else ""


def _header_map(ws, header_row: int) -> dict[str, int]:
    """Сопоставление «заголовок → номер колонки» по строке заголовков."""
    headers: dict[str, int] = {}
    for row in ws.iter_rows(min_row=header_row, max_row=header_row):
        for cell in row:
            title = _as_text(cell.value)
            if title and title not in headers:
                headers[title] = cell.column
    return headers


def _require_columns(headers: dict[str, int], required: tuple[str, ...], sheet: str) -> None:
    missing = [title for title in required if title not in headers]
    if missing:
        raise PriceFileError(
            f"В листе «{sheet}» отсутствуют обязательные колонки: {', '.join(missing)}"
        )


def _parse_composition(raw: str, option_id: str) -> tuple[tuple[str, bool], ...]:
    tokens: list[tuple[str, bool]] = []
    for token in (part.strip() for part in raw.split("+")):
        if not token:
            raise PriceFileError(
                f"Опция {option_id}: не удалось разобрать состав «{raw}» (пустой элемент)"
            )
        match = _TOKEN_RE.match(token)
        if not match:
            raise PriceFileError(
                f"Опция {option_id}: не удалось разобрать позицию состава «{token}» "
                f"(ожидается «E-…» или «E-… × М»)"
            )
        tokens.append((match.group("id"), bool(match.group("scaled"))))
    return tuple(tokens)


def _parse_visibility(raw: str, option_id: str) -> tuple[str, ...]:
    text = raw.strip()
    if text == "всегда":
        return FUELS
    if text.startswith("только"):
        match = _VISIBILITY_RE.search(text)
        fuel = match.group("fuel") if match else ""
        if fuel not in FUELS:
            raise PriceFileError(
                f"Опция {option_id}: неизвестное правило видимости «{raw}» "
                f"(ожидалось «всегда» или «только «…»» с типом топлива {', '.join(FUELS)})"
            )
        return (fuel,)
    raise PriceFileError(
        f"Опция {option_id}: неизвестное правило видимости «{raw}» (ожидалось «всегда» или «только «…»»)"
    )


def _load_equipment(ws, path: Path) -> dict[str, EquipmentItem]:
    headers = _header_map(ws, EQUIPMENT_HEADER_ROW)
    _require_columns(headers, REQUIRED_EQ_HEADERS, EQUIPMENT_SHEET)
    col_id = headers["ID"]
    col_name = headers["Наименование"]
    col_unit = headers["Привязка"]
    col_price = headers["Базовая цена (демо), ₽"]

    equipment: dict[str, EquipmentItem] = {}
    for row in ws.iter_rows(min_row=EQUIPMENT_HEADER_ROW + 1):
        item_id = _as_text(row[col_id - 1].value)
        name = _as_text(row[col_name - 1].value)
        unit = _as_text(row[col_unit - 1].value)
        raw_price = row[col_price - 1].value
        if not item_id and not name and raw_price is None:
            continue  # полностью пустая строка вне таблицы
        if not item_id:
            raise PriceFileError(
                f"Лист «{EQUIPMENT_SHEET}», строка {row[0].row}: не заполнен ID позиции"
            )
        if not isinstance(raw_price, (int, float)) or isinstance(raw_price, bool):
            shown = _as_text(raw_price) or "пусто"
            raise PriceFileError(
                f"Позиция {item_id}: цена «{shown}» не является числом "
                f"(колонка «Базовая цена (демо), ₽», строка {row[0].row}); "
                "значение не подменяется нулём"
            )
        if item_id in equipment:
            raise PriceFileError(f"Лист «{EQUIPMENT_SHEET}»: дублирующийся ID позиции {item_id}")
        equipment[item_id] = EquipmentItem(
            item_id=item_id,
            name=name,
            unit=unit,
            base_price=int(raw_price),
        )
    if not equipment:
        raise PriceFileError(f"Лист «{EQUIPMENT_SHEET}» не содержит позиций (файл: {path.name})")
    return equipment


def _load_options(ws, equipment: dict[str, EquipmentItem]) -> dict[str, OptionDef]:
    headers = _header_map(ws, OPTIONS_HEADER_ROW)
    _require_columns(headers, REQUIRED_OPT_HEADERS, OPTIONS_SHEET)
    cols = {title: headers[title] for title in REQUIRED_OPT_HEADERS}

    options: dict[str, OptionDef] = {}
    for row in ws.iter_rows(min_row=OPTIONS_HEADER_ROW + 1):
        option_id = _as_text(row[cols["ID опции"] - 1].value)
        label = _as_text(row[cols["Формулировка (скриншот S3)"] - 1].value)
        composition_raw = _as_text(row[cols["Позиции состава"] - 1].value)
        rule = _as_text(row[cols["Правило тарификации"] - 1].value)
        visibility_raw = _as_text(row[cols["Видимость"] - 1].value)
        if not option_id and not label and not composition_raw:
            continue
        if not option_id:
            raise PriceFileError(
                f"Лист «{OPTIONS_SHEET}», строка {row[0].row}: не заполнен ID опции"
            )
        if option_id in options:
            raise PriceFileError(f"Лист «{OPTIONS_SHEET}»: дублирующийся ID опции {option_id}")
        composition = _parse_composition(composition_raw, option_id)
        for item_id, _scaled in composition:
            if item_id not in equipment:
                raise PriceFileError(
                    f"Опция {option_id}: состав ссылается на неизвестную позицию «{item_id}»"
                )
        options[option_id] = OptionDef(
            option_id=option_id,
            label=label,
            rule=rule,
            composition=composition,
            visibility=_parse_visibility(visibility_raw, option_id),
        )
    if not options:
        raise PriceFileError("Лист «Опции» не содержит опций")
    return options


def load_prices(path: Path = DEFAULT_PRICES_PATH) -> PriceData:
    """Загрузить и провалидировать файл цен.

    Возвращает :class:`PriceData`; при отсутствии/повреждении файла или
    нарушении структуры возбуждает :class:`PriceFileError` с понятным
    сообщением (R-06). Файл открывается в режиме read-only и не изменяется.
    """
    path = Path(path)
    if not path.is_file():
        raise PriceFileError(f"Файл цен не найден: {path}")
    try:
        wb = load_workbook(path, read_only=True, data_only=True)
    except Exception as exc:  # повреждённый файл / не .xlsx (NFR-05, R-06)
        raise PriceFileError(
            f"Не удалось прочитать файл цен «{path.name}»: файл повреждён или "
            f"не является корректным .xlsx ({type(exc).__name__})"
        ) from exc
    try:
        for sheet_name in (EQUIPMENT_SHEET, OPTIONS_SHEET):
            if sheet_name not in wb.sheetnames:
                raise PriceFileError(
                    f"В файле цен отсутствует обязательный лист «{sheet_name}» "
                    f"(файл: {path.name}; листы: {', '.join(wb.sheetnames)})"
                )
        equipment = _load_equipment(wb[EQUIPMENT_SHEET], path)
        options = _load_options(wb[OPTIONS_SHEET], equipment)
    finally:
        wb.close()
    return PriceData(equipment=equipment, options=options, source_path=path)
