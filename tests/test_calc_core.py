"""Тесты расчётного ядра (specs/calculation-core, tasks.md 3.1–3.5).

Контрольные числа — реестр формул (formula-registry.md, разделы 4–5):
П1, П2, П3 и самопроверка НЦС на 2,8 МВт.
"""

from decimal import Decimal

from boiler_calculator.calc_core import (
    POWER_LIST_KW,
    calculate,
    chart_totals,
    ncs_indicator,
)

# Контрольный пример П1: 1000 кВт, газ, без опций.
P1_BASE = 13_550_270
P1_TOTAL = 16_260_324


def test_power_list():
    """Ряд мощности — 18 значений Nord, 300–15000 кВт (R-10)."""
    assert POWER_LIST_KW == (
        300, 400, 500, 600, 800, 1000, 2000, 3000, 4000, 5000,
        6000, 7000, 8000, 10000, 12000, 13000, 14000, 15000,
    )
    assert len(POWER_LIST_KW) == 18


def test_ncs_interpolation_28mw():
    """Самопроверка НЦС: 2,8 МВт → 11 871,94 тыс ₽/МВт (formula-registry, раздел 4)."""
    indicator, out_of_range = ncs_indicator(Decimal("2.8"))
    assert indicator == Decimal("11871.94")
    assert out_of_range is False


def test_ncs_interpolation_05mw():
    """Интерполяция на 0,5 МВт → 18 079,22 тыс ₽/МВт (контрольный П2)."""
    indicator, out_of_range = ncs_indicator(Decimal("0.5"))
    assert indicator == Decimal("18079.22")
    assert out_of_range is False


def test_ncs_out_of_range():
    """Вне диапазона 0,2–35 МВт — крайний показатель и пометка (F-02, tasks.md 3.2)."""
    indicator, out_of_range = ncs_indicator(Decimal("0.1"))
    assert indicator == Decimal("20796.59")
    assert out_of_range is True
    indicator, out_of_range = ncs_indicator(Decimal("36"))
    assert indicator == Decimal("5378.83")
    assert out_of_range is True


def test_p1_gas_no_options(price_data):
    """П1: итог 16 260 324 ₽, НДС 2 710 054 ₽ (F-01–F-05)."""
    result = calculate(1000, "газ", set(), price_data)
    assert result.base_cost_rub == P1_BASE
    assert result.option_lines == ()
    assert result.vat_rub == 2_710_054
    assert result.total_rub == P1_TOTAL
    assert result.out_of_ncs_range is False


def test_p2_gas_no_options(price_data):
    """П2: база 9 039 610 ₽, итог 10 847 532 ₽."""
    result = calculate(500, "газ", set(), price_data)
    assert result.base_cost_rub == 9_039_610
    assert result.total_rub == 10_847_532


def test_p3_diesel_no_options(price_data):
    """П3: дизель 2000 кВт — база 22 964 520 ₽ (×0,91), итог 27 557 424 ₽."""
    result = calculate(2000, "дизель", set(), price_data)
    assert result.base_cost_rub == 22_964_520
    assert result.total_rub == 27_557_424


def test_electricity_coefficient(price_data):
    """Электро — коэффициент 0,90 (F-03 🔮): база 12 195 240 ₽ на 1 МВт."""
    result = calculate(1000, "электричество", set(), price_data)
    assert result.base_cost_rub == 12_195_240


def test_out_of_range_note(price_data):
    """100 кВт (вне ряда UI) — крайний показатель 0,2 МВт и признак пометки."""
    result = calculate(100, "газ", set(), price_data)
    assert result.ncs_indicator_th == Decimal("20796.59")
    assert result.out_of_ncs_range is True
    assert result.base_cost_rub == 2_079_660  # 20796,59 × 0,1 МВт


def test_option_o04_scales_with_power(price_data):
    """O-04 при 1000 кВт = 522 000 ₽ (E-12 × 1 МВт + E-09 + E-10), tasks.md 3.4."""
    result = calculate(1000, "газ", {"O-04"}, price_data)
    assert result.option_lines == (
        ("O-04", "Сетевой контур с теплообменниками (независимый)", 522_000),
    )
    assert result.options_total_rub == 522_000
    assert result.total_rub == 16_886_724  # (13550,27 + 522) × 1,2


def test_option_o01_fixed_at_3000kw(price_data):
    """O-01 при 3000 кВт — без масштабирования: 313 000 ₽."""
    result = calculate(3000, "газ", {"O-01"}, price_data)
    assert result.option_lines[0][2] == 313_000


def test_option_o05_composition(price_data):
    """O-05 = E-13 + E-10 = 133 000 + 69 000 = 202 000 ₽."""
    result = calculate(1000, "газ", {"O-05"}, price_data)
    assert result.option_lines[0][2] == 202_000


def test_p1_with_option_o01_vat_and_total(price_data):
    """Смета П1 + O-01: НДС 2 772 654 ₽, итог 16 635 924 ₽ (specs/results-output)."""
    result = calculate(1000, "газ", {"O-01"}, price_data)
    assert result.base_cost_rub == P1_BASE
    assert result.options_total_rub == 313_000
    assert result.vat_rub == 2_772_654
    assert result.total_rub == 16_635_924


def test_hidden_options_excluded_from_calculation(price_data):
    """Скрытые по видимости опции не включаются в расчёт даже при выборе."""
    assert calculate(1000, "электричество", {"O-09", "O-10", "O-11"}, price_data).option_lines == ()
    assert calculate(1000, "дизель", {"O-09", "O-10"}, price_data).option_lines == ()
    gas = calculate(1000, "газ", {"O-09"}, price_data)
    assert gas.option_lines[0][2] == 500_000  # E-16 «Узел учёта газа»
    diesel = calculate(1000, "дизель", {"O-11"}, price_data)
    assert diesel.option_lines[0][2] == 181_000  # E-22 «Система снабжения дизтопливом»


def test_chart_totals_match_calculations(price_data):
    """График — итоги с НДС по ряду мощностей для текущей конфигурации."""
    selected = {"O-01"}
    totals = chart_totals("газ", selected, price_data)
    assert len(totals) == len(POWER_LIST_KW)
    for power_kw, total in zip(POWER_LIST_KW, totals):
        assert total == calculate(power_kw, "газ", selected, price_data).total_rub


def test_invalid_inputs(price_data):
    """Ядро отклоняет недопустимые входные данные."""
    for power_kw, fuel in ((0, "газ"), (-5, "газ"), (1000, "дрова")):
        try:
            calculate(power_kw, fuel, set(), price_data)
        except ValueError:
            continue
        raise AssertionError(f"ожидался ValueError для ({power_kw}, {fuel})")
