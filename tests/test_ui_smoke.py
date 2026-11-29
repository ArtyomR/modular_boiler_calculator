"""Smoke-тест интерфейса (tasks.md 4.1–4.5, приёмка 6.1/6.3).

Запускает окно свёрнутым (``withdraw``), управляет виджетами программно.
Требует доступный дисплей для Tk; иначе тест пропускается. Корень Tk
гарантированно уничтожается (context manager) — падение одного теста
не влияет на остальные.
"""

import time
from contextlib import contextmanager

import pytest

from boiler_calculator.calc_core import POWER_LIST_KW
from boiler_calculator.ui import DEMO_NOTICE, NO_POWER_NOTICE, CalculatorApp

tk = pytest.importorskip("tkinter")


def _make_root():
    try:
        root = tk.Tk()
    except tk.TclError as exc:  # нет дисплея (headless)
        pytest.skip(f"Tk недоступен: {exc}")
    root.withdraw()
    return root


@contextmanager
def ui_app(price_data=None, load_error=None):
    """Приложение в скрытом окне; корень Tk уничтожается в любом случае."""
    root = _make_root()
    try:
        yield CalculatorApp(root, price_data, load_error)
    finally:
        root.destroy()


def _summary_rows(app) -> list[tuple[str, str]]:
    return [
        tuple(str(value) for value in app.summary_tree.item(item)["values"])
        for item in app.summary_tree.get_children()
    ]


def test_no_power_selected_shows_prompt(price_data):
    """Без выбранной мощности расчёт не выполняется (specs/parameter-input)."""
    with ui_app(price_data) as app:
        app.root.update()
        assert app.status_label.cget("text") == NO_POWER_NOTICE
        assert _summary_rows(app) == []


def test_summary_p1_and_auto_recalc(price_data):
    """П1 через интерфейс: смета, график, авторасчёт и время < 5 с (tasks.md 4.4, 6.1)."""
    with ui_app(price_data) as app:
        app.root.update()

        app.power_var.set("1000")
        app.recalculate()
        app.root.update()
        rows = _summary_rows(app)
        assert ("Мощность котельной", "1000 кВт") in rows
        assert ("Тип топлива", "Газ") in rows
        assert ("Базовая стоимость котельной (НЦС, без НДС)", "13 550 270") in rows
        assert ("НДС 20%", "2 710 054") in rows
        assert ("ИТОГО с НДС", "16 260 324") in rows

        # включение опции O-01 перестраивает смету автоматически
        app.option_vars["O-01"].set(True)
        app.recalculate()
        app.root.update()
        rows = _summary_rows(app)
        assert any("Опция O-01" in row[0] and row[1] == "313 000" for row in rows)
        assert ("НДС 20%", "2 772 654") in rows
        assert ("ИТОГО с НДС", "16 635 924") in rows

        # на графике — 18 точек ряда мощности
        axes = app.figure.axes[0]
        assert len(axes.lines[0].get_xdata()) == len(POWER_LIST_KW)

        # время пересчёта при изменении входа — менее 5 секунд (NFR-04, R-17)
        app.option_vars["O-01"].set(False)
        app.power_var.set("2000")
        app.fuel_var.set("дизель")
        start = time.perf_counter()
        app.recalculate()
        app.root.update()
        elapsed = time.perf_counter() - start
        assert elapsed < 5.0, f"пересчёт занял {elapsed:.2f} с"
        assert ("ИТОГО с НДС", "27 557 424") in _summary_rows(app)  # П3 через интерфейс

        # П2 через интерфейс (приёмка 6.1)
        app.fuel_var.set("газ")
        app._on_fuel_change()
        app.power_var.set("500")
        app.recalculate()
        app.root.update()
        assert ("ИТОГО с НДС", "10 847 532") in _summary_rows(app)


def test_option_visibility_by_fuel(price_data):
    """Видимость опций по топливу: O-09/O-10 — газ, O-11 — дизель (tasks.md 4.1)."""
    with ui_app(price_data) as app:
        app.root.update()

        def hidden_option_ids():
            hidden = set()
            for widget in app.options_frame.winfo_children():
                if not widget.grid_info():  # grid_remove → скрыт
                    hidden.add(widget.option_id)
            return hidden

        assert hidden_option_ids() == {"O-11"}  # газ: O-09/O-10 видимы, O-11 — только «дизель»
        app.fuel_var.set("дизель")
        app._on_fuel_change()
        app.root.update()
        assert hidden_option_ids() == {"O-09", "O-10"}
        app.fuel_var.set("электричество")
        app._on_fuel_change()
        app.root.update()
        assert hidden_option_ids() == {"O-09", "O-10", "O-11"}


def test_fr06_fields_do_not_change_total(price_data):
    """Поля FR-06 отображаются в параметрах, итог не изменяется (FR-06 🔮)."""
    with ui_app(price_data) as app:
        app.root.update()
        app.power_var.set("1000")
        app.recalculate()
        app.root.update()
        total_before = dict(_summary_rows(app))["ИТОГО с НДС"]

        app.pressure_var.set("0.6")
        app.temperature_var.set("95")
        app.climate_var.set("II климатический район")
        app.recalculate()
        app.root.update()
        rows = _summary_rows(app)
        assert ("Давление", "0.6") in rows
        assert ("Температура", "95") in rows
        assert ("Климатические условия", "II климатический район") in rows
        assert dict(rows)["ИТОГО с НДС"] == total_before == "16 260 324"


def test_demo_notice_present(price_data):
    """Пометка демо-версии присутствует в результатах и на графике (BR-05, OUT-04)."""
    with ui_app(price_data) as app:
        app.root.update()
        app.power_var.set("1000")
        app.recalculate()
        app.root.update()
        assert app.demo_label.cget("text") == DEMO_NOTICE
        assert "демонстрационная" in app.figure.axes[0].get_title()


def _all_texts(widget) -> list[str]:
    texts = []
    try:
        texts.append(str(widget.cget("text")))
    except (tk.TclError, AttributeError):
        pass
    for child in widget.winfo_children():
        texts.extend(_all_texts(child))
    return texts


def test_no_export_or_print_commands(price_data):
    """В интерфейсе нет команд экспорта/печати/сохранения (R-12, OUT-03)."""
    forbidden = ("экспорт", "печать", "сохранить")
    with ui_app(price_data) as app:
        texts = [text.lower() for text in _all_texts(app.root)]
        for word in forbidden:
            assert not any(word in text for text in texts), f"найдено «{word}» в интерфейсе"


def test_load_error_dialog_without_crash(monkeypatch):
    """Ошибка файла цен: диалог и работоспособное приложение без краха (tasks.md 4.5)."""
    shown: list[tuple[str, str]] = []
    monkeypatch.setattr(
        "boiler_calculator.ui.messagebox.showerror",
        lambda title, message: shown.append((title, message)),
    )
    with ui_app(None, "Файл цен не найден: data/prices_demo.xlsx") as app:
        app.root.after(300, app.root.quit)  # quit завершает mainloop, destroy — в context manager
        app.root.mainloop()
        assert shown and "не найден" in shown[0][1]
        assert "disabled" in app.power_box.state()  # ввод заблокирован, приложение живо
