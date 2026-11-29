"""Расчётное ядро по реестру формул (specs/calculation-core).

Источник расчётной логики — НЦС 81-02-19-2024, Сборник № 19 «Котельные»
(формулы F-01–F-05 в docs/analysis/formula-registry.md):

- F-01: С_база = НЦСi(P) × М × Ктоплива, М = P/1000; коэффициенты НЦС-методики
  фиксированы: Кпер = Кпер/зон = Крег = Кс = 1, Зр = 0, Ипр = 1 (демо 🔮);
- F-02: НЦСi(P) — линейная интерполяция таблицы 19-02-001; вне диапазона
  0,2–35 МВт экстраполяция запрещена — ближайший крайний показатель с пометкой;
- F-03: Ктоплива — газ 1,00 (база НЦС); дизель 0,91 🔮; электро 0,90 🔮;
- F-04: С_опции = Σ цен позиций состава из файла цен; «на 1 МВт» — × М;
- F-05: Итог = (С_база + С_опции) × 1,2 (НДС 20%).

Арифметика — Decimal в тыс ₽ с точностью 2 знака (half-up) на каждом шаге,
итоговые суммы — целые ₽ (design.md, решение 9); контрольные примеры П1–П3
реестра воспроизводятся точно.
"""

from __future__ import annotations

from dataclasses import dataclass
from decimal import Decimal, ROUND_HALF_UP

from .price_file import FUELS, PriceData

# Ряд мощности UI — список Nord, R-10 (competitor-parameters.md, раздел 7).
POWER_LIST_KW: tuple[int, ...] = (
    300, 400, 500, 600, 800, 1000, 2000, 3000, 4000, 5000,
    6000, 7000, 8000, 10000, 12000, 13000, 14000, 15000,
)

# Таблица 19-02-001 НЦС 81-02-19-2024 «Котельные», блок «блочно-модульные, газовые»:
# (мощность, МВт) → (НЦСi, тыс ₽/МВт без НДС); formula-registry.md, раздел 4.
NCS_TABLE: tuple[tuple[Decimal, Decimal], ...] = (
    (Decimal("0.2"), Decimal("20796.59")),
    (Decimal("1"), Decimal("13550.27")),
    (Decimal("3"), Decimal("11685.46")),
    (Decimal("5"), Decimal("7865.80")),
    (Decimal("10.5"), Decimal("7267.01")),
    (Decimal("20.8"), Decimal("5363.25")),
    (Decimal("35"), Decimal("5378.83")),
)
NCS_MIN_MW = NCS_TABLE[0][0]
NCS_MAX_MW = NCS_TABLE[-1][0]

# F-03: коэффициент вида топлива (дизель/электро — предположения 🔮).
FUEL_COEFFICIENTS: dict[str, Decimal] = {
    "газ": Decimal("1.00"),
    "дизель": Decimal("0.91"),
    "электричество": Decimal("0.90"),
}

# F-05: НДС 20% (гл. 21 НК РФ); применение к сумме — демо-упрощение 🔮.
VAT_MULTIPLIER = Decimal("1.2")

_TWO = Decimal("0.01")


def _q2(value: Decimal) -> Decimal:
    """Округление до 0,01 тыс ₽, half-up (design.md, решение 9)."""
    return value.quantize(_TWO, rounding=ROUND_HALF_UP)


def _rub(value_th: Decimal) -> int:
    """Перевод тыс ₽ в целые ₽ (half-up) для отображения."""
    return int((value_th * 1000).quantize(Decimal("1"), rounding=ROUND_HALF_UP))


def ncs_indicator(power_mw: Decimal) -> tuple[Decimal, bool]:
    """Удельный показатель НЦСi(P), тыс ₽/МВт (F-02).

    Возвращает пару (показатель, признак выхода за диапазон 0,2–35 МВт).
    Вне диапазона — ближайший крайний табличный показатель (экстраполяция
    запрещена правилами НЦС).
    """
    if power_mw <= NCS_MIN_MW:
        return NCS_TABLE[0][1], power_mw < NCS_MIN_MW
    if power_mw >= NCS_MAX_MW:
        return NCS_TABLE[-1][1], power_mw > NCS_MAX_MW
    for (m1, v1), (m2, v2) in zip(NCS_TABLE, NCS_TABLE[1:]):
        if m1 <= power_mw <= m2:
            share = (power_mw - m1) / (m2 - m1)
            return _q2(v1 + (v2 - v1) * share), False
    raise AssertionError("недостижимо: мощность внутри диапазона НЦС")


@dataclass(frozen=True)
class CalculationResult:
    """Результат расчёта конфигурации (смета, specs/results-output)."""

    power_kw: int
    power_mw: Decimal
    fuel: str
    ncs_indicator_th: Decimal  # тыс ₽/МВт
    out_of_ncs_range: bool
    base_cost_rub: int  # С_база без НДС
    option_lines: tuple[tuple[str, str, int], ...]  # (ID опции, наименование, цена ₽)
    options_total_rub: int
    vat_rub: int
    total_rub: int  # итог с НДС


def calculate(
    power_kw: int,
    fuel: str,
    selected_option_ids: set[str],
    price_data: PriceData,
) -> CalculationResult:
    """Рассчитать стоимость конфигурации по формулам F-01–F-05.

    Скрытые по видимости опции в расчёт не включаются, даже если отмечены
    (specs/parameter-input, правило видимости).
    """
    if power_kw <= 0:
        raise ValueError("Мощность должна быть положительным числом кВт")
    if fuel not in FUEL_COEFFICIENTS:
        raise ValueError(f"Неизвестный тип топлива: {fuel!r} (ожидается {', '.join(FUELS)})")

    power_mw = Decimal(power_kw) / Decimal(1000)
    ncs_i, out_of_range = ncs_indicator(power_mw)
    # F-01: С_база = НЦСi × М × Ктоплива
    base_th = _q2(ncs_i * power_mw * FUEL_COEFFICIENTS[fuel])

    option_lines: list[tuple[str, str, int]] = []
    options_total_th = Decimal("0")
    for option_id in sorted(price_data.options):
        option = price_data.options[option_id]
        if option_id not in selected_option_ids or not option.is_visible(fuel):
            continue
        # F-04: сумма цен позиций состава; «× М» / «на 1 МВт» — масштабирование
        option_th = sum(
            (
                _q2(Decimal(price_data.equipment[item_id].base_price) / Decimal(1000) * power_mw)
                if scaled
                else Decimal(price_data.equipment[item_id].base_price) / Decimal(1000)
            )
            for item_id, scaled in option.composition
        )
        option_lines.append((option.option_id, option.label, _rub(option_th)))
        options_total_th += option_th

    base_rub = _rub(base_th)
    options_total_rub = _rub(options_total_th)
    # F-05: Итог = (С_база + С_опции) × 1,2
    total_rub = _rub((base_th + options_total_th) * VAT_MULTIPLIER)
    vat_rub = total_rub - base_rub - options_total_rub

    return CalculationResult(
        power_kw=power_kw,
        power_mw=power_mw,
        fuel=fuel,
        ncs_indicator_th=ncs_i,
        out_of_ncs_range=out_of_range,
        base_cost_rub=base_rub,
        option_lines=tuple(option_lines),
        options_total_rub=options_total_rub,
        vat_rub=vat_rub,
        total_rub=total_rub,
    )


def chart_totals(
    fuel: str,
    selected_option_ids: set[str],
    price_data: PriceData,
    power_list: tuple[int, ...] = POWER_LIST_KW,
) -> list[int]:
    """Итоги с НДС для ряда мощностей — данные графика «стоимость от мощности»."""
    return [
        calculate(power_kw, fuel, selected_option_ids, price_data).total_rub
        for power_kw in power_list
    ]
