"""Настольный интерфейс калькулятора (Tkinter; specs/parameter-input, results-output, app-shell).

Один экран: слева — ввод параметров (мощность, топливо, 11 опций, поля FR-06),
справа — результаты (смета + единственный график «стоимость от мощности»).
Пересчёт выполняется автоматически при изменении любого входа (FR-10, NFR-04).
Интерфейс полностью на русском языке (R-18, NFR-06).
"""

from __future__ import annotations

import tkinter as tk
from tkinter import messagebox, ttk

from matplotlib.backends.backend_tkagg import FigureCanvasTkAgg
from matplotlib.figure import Figure
from matplotlib.ticker import FuncFormatter

from .calc_core import POWER_LIST_KW, CalculationResult, calculate, chart_totals
from .price_file import PriceData
from .price_source import get_price_data

DEMO_NOTICE = "Демонстрационная версия. Цены условные."
NO_POWER_NOTICE = "Укажите мощность котельной"
REFRESH_BUTTON_TEXT = "Обновить цены с Диска"  # спека price-file-access v2
SOURCE_DISK_TEXT = "Цены: Яндекс Диск"
SOURCE_ERROR_COLOR = "#B00000"  # заметная пометка fallback (спека v2)
SOURCE_NORMAL_COLOR = "#444444"


def _rub_str(amount: int) -> str:
    return f"{amount:,}".replace(",", " ")


class CalculatorApp:
    """Главное окно приложения."""

    def __init__(
        self,
        root: tk.Tk,
        price_data: PriceData | None,
        load_error: str | None,
        source_text: str | None = None,
        source_fallback: bool = False,
    ):
        self.root = root
        self.price_data = price_data
        root.title("Калькулятор стоимости модульных котельных")
        root.minsize(960, 560)

        self.power_var = tk.StringVar(value="")
        self.fuel_var = tk.StringVar(value="газ")
        self.pressure_var = tk.StringVar()  # FR-06: давление
        self.temperature_var = tk.StringVar()  # FR-06: температура
        self.climate_var = tk.StringVar()  # FR-06: климатические условия
        self.option_vars: dict[str, tk.BooleanVar] = {}
        self.source_text = source_text  # статус источника цен (спека price-file-access v2)

        self._build_input_panel()
        self._build_results_panel()
        if self.source_text:
            self._set_source_text(self.source_text, source_fallback)
        if load_error:
            self._show_load_error(load_error)
        else:
            self.recalculate()

    # --- построение интерфейса -------------------------------------------------

    def _build_input_panel(self) -> None:
        panel = ttk.Frame(self.root, padding=10)
        panel.pack(side="left", fill="y")

        ttk.Label(panel, text="ШАГ 1. Параметры котельной", font=("", 10, "bold")).pack(
            anchor="w", pady=(0, 4)
        )
        ttk.Label(panel, text="Мощность котельной, кВт (обязательно):").pack(anchor="w")
        self.power_box = ttk.Combobox(
            panel,
            textvariable=self.power_var,
            values=[str(p) for p in POWER_LIST_KW],
            state="readonly",
            width=12,
        )
        self.power_box.pack(anchor="w", pady=(2, 8))
        self.power_box.bind("<<ComboboxSelected>>", lambda _e: self.recalculate())

        ttk.Label(panel, text="Тип топлива:").pack(anchor="w")
        for fuel in ("газ", "дизель", "электричество"):
            ttk.Radiobutton(
                panel, text=fuel.capitalize(), value=fuel, variable=self.fuel_var,
                command=self._on_fuel_change,
            ).pack(anchor="w")

        ttk.Label(panel, text="ШАГ 2. Дополнительные опции", font=("", 10, "bold")).pack(
            anchor="w", pady=(10, 4)
        )
        self.options_frame = ttk.Frame(panel)
        self.options_frame.pack(anchor="w")
        self._rebuild_options()

        ttk.Label(panel, text="Прочие параметры (в демо-версии на стоимость не влияют)",
                  font=("", 10, "bold")).pack(anchor="w", pady=(12, 4))
        for label_text, var in (
            ("Давление, МПа:", self.pressure_var),
            ("Температура, °C:", self.temperature_var),
            ("Климатические условия:", self.climate_var),
        ):
            row = ttk.Frame(panel)
            row.pack(anchor="w", pady=1)
            ttk.Label(row, text=label_text, width=20).pack(side="left")
            entry = ttk.Entry(row, textvariable=var, width=16)
            entry.pack(side="left")
            var.trace_add("write", lambda *_a: self.recalculate())

    def _build_results_panel(self) -> None:
        panel = ttk.Frame(self.root, padding=10)
        panel.pack(side="left", fill="both", expand=True)

        # Кнопка обновления и статус источника цен (спека price-file-access v2)
        source_row = ttk.Frame(panel)
        source_row.pack(fill="x", pady=(0, 4))
        self.refresh_button = ttk.Button(
            source_row, text=REFRESH_BUTTON_TEXT, command=self._refresh_prices
        )
        self.refresh_button.pack(side="left")
        self.source_label = ttk.Label(source_row, text="", foreground=SOURCE_NORMAL_COLOR)
        self.source_label.pack(side="left", padx=(10, 0))

        self.status_label = ttk.Label(panel, text="", foreground="#B00000")
        self.status_label.pack(anchor="w", pady=(0, 4))

        columns = ("article", "amount")
        self.summary_tree = ttk.Treeview(panel, columns=columns, show="headings", height=11)
        self.summary_tree.heading("article", text="Статья затрат")
        self.summary_tree.heading("amount", text="Сумма, ₽")
        self.summary_tree.column("article", width=380, anchor="w")
        self.summary_tree.column("amount", width=140, anchor="e")
        self.summary_tree.tag_configure("total", font=("", 10, "bold"))
        self.summary_tree.tag_configure("note", foreground="#B00000")
        self.summary_tree.pack(fill="x")

        self.demo_label = ttk.Label(panel, text=DEMO_NOTICE, foreground="#B00000")
        self.demo_label.pack(anchor="w", pady=(2, 6))

        self.figure = Figure(figsize=(6.4, 3.4), dpi=96)
        self.chart_canvas = FigureCanvasTkAgg(self.figure, master=panel)
        self.chart_canvas.get_tk_widget().pack(fill="both", expand=True)

    # --- поведение -------------------------------------------------------------

    def _set_source_text(self, text: str, is_fallback: bool = False) -> None:
        """Статус источника цен; fallback — заметная красная пометка (спека v2)."""
        self.source_text = text
        self.source_label.config(
            text=text,
            foreground=SOURCE_ERROR_COLOR if is_fallback else SOURCE_NORMAL_COLOR,
        )

    def _rebuild_options(self) -> None:
        """Перестроить чекбоксы опций по новым ценам (перечень мог измениться)."""
        for widget in self.options_frame.winfo_children():
            widget.destroy()
        self.option_vars = {}
        if self.price_data is not None:
            for option_id in sorted(self.price_data.options):
                option = self.price_data.options[option_id]
                var = tk.BooleanVar(value=False)
                self.option_vars[option_id] = var
                check = ttk.Checkbutton(
                    self.options_frame,
                    text=option.label,
                    variable=var,
                    command=self.recalculate,
                )
                check.grid(sticky="w", pady=1)
                check.option_id = option_id  # type: ignore[attr-defined]
        self._update_option_visibility()

    def _refresh_prices(self) -> None:
        """Кнопка «Обновить цены с Диска»: повторная загрузка без перезапуска (спека v2)."""
        was_error = self.price_data is None
        result = get_price_data()
        if result.price_data is None:
            message = result.load_error or "Не удалось получить цены с Яндекс Диска"
            if was_error:
                self._show_load_error(message)  # расчёт так и недоступен (R-06)
            else:
                messagebox.showerror("Обновление цен", message)  # прежние цены сохранены
            return
        self.price_data = result.price_data
        if was_error:
            self.power_box.config(state="readonly")  # восстановление после ошибки загрузки
        self._rebuild_options()  # выделения сбрасываются: перечень опций мог измениться
        self._set_source_text(
            result.fallback_notice or SOURCE_DISK_TEXT,
            is_fallback=result.fallback_notice is not None,
        )
        self.status_label.config(text="")
        self.recalculate()

    def _show_load_error(self, message: str) -> None:
        """Ошибка файла цен: сообщение без аварийного завершения (specs/app-shell)."""
        self.status_label.config(text=message)
        self.power_box.config(state="disabled")
        for widget in self.options_frame.winfo_children():
            widget.state(["disabled"])
        self.root.after(200, lambda: messagebox.showerror("Ошибка загрузки файла цен", message))

    def _on_fuel_change(self) -> None:
        self._update_option_visibility()
        self.recalculate()

    def _update_option_visibility(self) -> None:
        """Правила видимости опций по топливу (лист «Опции», specs/parameter-input)."""
        fuel = self.fuel_var.get()
        for widget in self.options_frame.winfo_children():
            option_id = getattr(widget, "option_id", None)
            if option_id is None or self.price_data is None:
                continue
            if self.price_data.options[option_id].is_visible(fuel):
                widget.grid()
            else:
                widget.grid_remove()

    def _current_selection(self) -> set[str]:
        return {oid for oid, var in self.option_vars.items() if var.get()}

    def _fill_summary(self, result: CalculationResult) -> None:
        tree = self.summary_tree
        tree.delete(*tree.get_children())
        tree.insert("", "end", values=("Мощность котельной", f"{result.power_kw} кВт"))
        tree.insert("", "end", values=("Тип топлива", result.fuel.capitalize()))
        for label, var in (
            ("Давление", self.pressure_var),
            ("Температура", self.temperature_var),
            ("Климатические условия", self.climate_var),
        ):
            value = var.get().strip()
            if value:
                tree.insert("", "end", values=(label, value))
        tree.insert(
            "",
            "end",
            values=("Базовая стоимость котельной (НЦС, без НДС)", _rub_str(result.base_cost_rub)),
        )
        if result.out_of_ncs_range:
            tree.insert(
                "",
                "end",
                tags=("note",),
                values=("Мощность вне диапазона НЦС 0,2–35 МВт — применён крайний показатель", ""),
            )
        for option_id, label, cost in result.option_lines:
            tree.insert("", "end", values=(f"Опция {option_id} «{label}»", _rub_str(cost)))
        tree.insert("", "end", values=("НДС 20%", _rub_str(result.vat_rub)))
        tree.insert("", "end", tags=("total",), values=("ИТОГО с НДС", _rub_str(result.total_rub)))

    def _draw_chart(self, fuel: str, selected: set[str]) -> None:
        """Единственный график «стоимость от мощности» (FR-13, OUT-02, R-13)."""
        self.figure.clear()
        axis = self.figure.add_subplot(111)
        totals = chart_totals(fuel, selected, self.price_data)
        axis.plot(POWER_LIST_KW, totals, marker="o", color="#1F4E78")
        axis.set_title(f"Зависимость стоимости от мощности ({DEMO_NOTICE.lower()})", fontsize=9)
        axis.set_xlabel("Мощность, кВт")
        axis.set_ylabel("Стоимость с НДС, ₽")
        axis.grid(True, alpha=0.3)
        axis.yaxis.set_major_formatter(
            FuncFormatter(lambda value, _pos: f"{int(value):,}".replace(",", " "))
        )
        self.figure.tight_layout()
        self.chart_canvas.draw_idle()

    def recalculate(self) -> None:
        """Автоматический пересчёт при изменении любого входа (FR-10)."""
        if self.price_data is None:
            return
        power_text = self.power_var.get()
        if not power_text:
            self.summary_tree.delete(*self.summary_tree.get_children())
            self.status_label.config(text=NO_POWER_NOTICE, foreground="#555555")
            self.figure.clear()
            self.chart_canvas.draw_idle()
            return
        self.status_label.config(text="")
        fuel = self.fuel_var.get()
        selected = self._current_selection()
        result = calculate(int(power_text), fuel, selected, self.price_data)
        self._fill_summary(result)
        self._draw_chart(fuel, selected)


def main() -> None:
    """Точка входа: цены с Яндекс Диска (или fallback) и запуск окна (specs/app-shell, спека v2)."""
    root = tk.Tk()
    result = get_price_data()
    CalculatorApp(
        root,
        result.price_data,
        result.load_error,
        source_text=(result.fallback_notice or SOURCE_DISK_TEXT) if result.price_data else None,
        source_fallback=result.fallback_notice is not None,
    )
    root.mainloop()


if __name__ == "__main__":
    main()
