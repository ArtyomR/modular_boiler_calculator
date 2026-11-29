"""Источник цен — Яндекс Диск (specs/price-file-access, change v2-yandex-disk-price-source).

Приложение скачивает ``prices_demo.xlsx`` по публичной ссылке через публичное
API Яндекс Диска (``cloud-api.yandex.net`` → download-URL) — без учётных данных
(design, решение 1). Транспорт — системный curl (Schannel TLS; есть в
Windows 10/11 из коробки): TLS Python (urllib/requests) ненадёжен на сети
разработки — DPI рвёт соединения на телах >~50 КБ (наработки yandex-disk-skill,
S5; design, решение 2). rclone в runtime не используется — только в dev-цикле
публикации файла на Диск.

Скачанный файл валидируется той же функцией :func:`price_file.load_prices`, что
и локальный v1 (R-08 — формат тот же). Разграничение исходов (design, решение 6):

- сеть/таймаут/ошибка curl/невалидный ответ API → *недоступность* → fallback на
  локальный ``data/prices_demo.xlsx`` с пометкой, при его отсутствии — ошибка R-06;
- скачанный файл не прошёл структурную валидацию → *явная ошибка* без fallback —
  сломанный файл на Диске не маскируется локальными ценами.
"""

from __future__ import annotations

import json
import os
import subprocess
import tempfile
from dataclasses import dataclass
from pathlib import Path
from urllib.parse import quote

from .paths import DEFAULT_PRICES_PATH
from .price_file import PriceData, PriceFileError, load_prices

PRICE_SOURCE_URL = "https://disk.yandex.ru/i/h0OZLll8sz9dIQ"

# Публичное API Яндекс Диска: resolve download-URL по публичной ссылке (без OAuth).
_PUBLIC_API_URL = "https://cloud-api.yandex.net/v1/disk/public/resources/download"

# Таймауты curl: соединение 5 с, операция до 15 с (design, решение 4).
_CURL_TIMEOUT_ARGS = ("--connect-timeout", "5", "--max-time", "15")

FALLBACK_NOTICE = "Диск недоступен — цены из локального файла"


class PriceSourceUnavailable(Exception):
    """Яндекс Диск недоступен (сеть, таймаут, ошибка curl/API) — основание для fallback."""


class PriceSourceError(Exception):
    """Скачанный файл цен не прошёл валидацию — явная ошибка без fallback (design, решение 6)."""


@dataclass(frozen=True)
class PriceSourceResult:
    """Результат получения цен при запуске приложения или обновлении по кнопке.

    - ``price_data`` и ``load_error=None`` — цены загружены (с Диска либо
      fallback с ``fallback_notice``);
    - ``price_data=None`` и ``load_error`` — цены недоступны (R-06), расчёт не
      выполняется.
    """

    price_data: PriceData | None = None
    load_error: str | None = None
    fallback_notice: str | None = None


def _run_curl(extra_args: tuple[str, ...]) -> bytes:
    """Выполнить curl и вернуть stdout; любая ошибка — недоступность источника."""
    command = ["curl", "-fsS", *_CURL_TIMEOUT_ARGS, *extra_args]
    try:
        completed = subprocess.run(command, capture_output=True, check=False, timeout=30)
    except FileNotFoundError as exc:
        raise PriceSourceUnavailable(f"curl не найден ({exc})") from exc
    except subprocess.TimeoutExpired as exc:
        raise PriceSourceUnavailable(f"curl не завершился за отведённое время ({exc})") from exc
    if completed.returncode != 0:
        stderr = completed.stderr.decode("utf-8", "replace").strip() or "без деталей"
        raise PriceSourceUnavailable(
            f"curl завершился с кодом {completed.returncode}: {stderr}"
        )
    return completed.stdout


def resolve_download_url(public_url: str = PRICE_SOURCE_URL) -> str:
    """Запросить download-URL файла по публичной ссылке (первый шаг, без скачивания)."""
    api_url = f"{_PUBLIC_API_URL}?public_key={quote(public_url, safe='')}"
    payload = _run_curl((api_url,))
    try:
        href = json.loads(payload.decode("utf-8"))["href"]
    except (ValueError, KeyError, TypeError) as exc:
        raise PriceSourceUnavailable(
            f"публичное API не вернуло ссылку на скачивание ({type(exc).__name__})"
        ) from exc
    if not isinstance(href, str) or not href:
        raise PriceSourceUnavailable("публичное API вернуло пустую ссылку на скачивание")
    return href


def download_price_file(public_url: str = PRICE_SOURCE_URL) -> Path:
    """Скачать файл цен во временный каталог ОС; вернуть путь к нему.

    Вызывает :class:`PriceSourceUnavailable` при недоступности источника.
    Временный файл создаётся с суффиксом ``.xlsx``; при ошибке скачивания
    удаляется перед выходом.
    """
    href = resolve_download_url(public_url)
    handle, raw_name = tempfile.mkstemp(prefix="prices_", suffix=".xlsx")
    os.close(handle)  # curl сам создаст/перезапишет файл по пути
    path = Path(raw_name)
    try:
        _run_curl(("-L", "-o", str(path), href))
    except PriceSourceUnavailable:
        path.unlink(missing_ok=True)
        raise
    return path


def get_price_data() -> PriceSourceResult:
    """Получить цены: с Яндекс Диска, при недоступности — локальный fallback.

    Ветки (design, решение 4):
    - Диск доступен → валидация скачанного файла; валидационная ошибка — явная,
      без fallback (:class:`PriceSourceError`);
    - Диск недоступен → локальный ``data/prices_demo.xlsx`` с пометкой
      :data:`FALLBACK_NOTICE`; локального нет → ошибка R-06.
    """
    tmp_path: Path | None = None
    try:
        try:
            tmp_path = download_price_file()
        except PriceSourceUnavailable as exc:
            return _local_fallback(exc)
        try:
            data = load_prices(tmp_path)
        except PriceFileError as exc:
            raise PriceSourceError(
                f"Скачанный с Яндекс Диска файл цен не прошёл проверку: {exc}"
            ) from exc
        return PriceSourceResult(price_data=data)
    except PriceSourceError as exc:
        return PriceSourceResult(load_error=str(exc))
    finally:
        if tmp_path is not None:
            tmp_path.unlink(missing_ok=True)


def _local_fallback(exc: PriceSourceUnavailable) -> PriceSourceResult:
    """Резервная загрузка локального файла; при её неудаче — ошибка R-06."""
    try:
        data = load_prices(DEFAULT_PRICES_PATH)
    except PriceFileError as local_exc:
        return PriceSourceResult(
            load_error=(
                f"Не удалось скачать файл цен с Яндекс Диска ({exc}); "
                f"резервный локальный файл недоступен: {local_exc}"
            )
        )
    return PriceSourceResult(price_data=data, fallback_notice=FALLBACK_NOTICE)
