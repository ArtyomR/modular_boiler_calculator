"""Тесты источника цен — Яндекс Диск (change v2-yandex-disk-price-source, tasks.md 1.1–1.3).

Сеть не используется: subprocess.run подменяется (tasks.md 1.1/1.2 — мок subprocess).
"""

import json
import subprocess
import tempfile
from pathlib import Path

import pytest

from boiler_calculator import price_source
from boiler_calculator.paths import DEFAULT_PRICES_PATH
from boiler_calculator.price_file import PriceData
from boiler_calculator.price_source import (
    FALLBACK_NOTICE,
    PriceSourceResult,
    PriceSourceUnavailable,
    download_price_file,
    get_price_data,
    resolve_download_url,
)

DOWNLOAD_URL = "https://downloader.disk.yandex.ru/disk/…/prices_demo.xlsx"


class _Completed:
    """Минимальная имитация subprocess.CompletedProcess."""

    def __init__(self, returncode: int = 0, stdout: bytes = b"", stderr: bytes = b""):
        self.returncode = returncode
        self.stdout = stdout
        self.stderr = stderr


def _patch_run(monkeypatch, handler) -> list[list[str]]:
    """Подменить subprocess.run; handler(command) -> _Completed. Возвращает команды."""
    commands: list[list[str]] = []

    def fake_run(command, **_kwargs):
        commands.append(list(command))
        return handler(list(command))

    monkeypatch.setattr(subprocess, "run", fake_run)
    return commands


def test_resolve_returns_href_and_uses_curl_flags(monkeypatch):
    """Resolve: системный curl с таймаутами и URL-кодированием public_key (tasks.md 1.1)."""
    payload = json.dumps({"href": DOWNLOAD_URL}).encode("utf-8")

    def handler(command):
        assert command[0] == "curl"
        assert "-fsS" in command
        assert "--connect-timeout" in command and "5" in command
        assert "--max-time" in command and "15" in command
        return _Completed(stdout=payload)

    commands = _patch_run(monkeypatch, handler)
    assert resolve_download_url() == DOWNLOAD_URL
    [command] = commands
    api_command = " ".join(command)
    assert "cloud-api.yandex.net/v1/disk/public/resources/download" in api_command
    assert "https%3A%2F%2Fdisk.yandex.ru%2Fi%2Fh0OZLll8sz9dIQ" in api_command


@pytest.mark.parametrize(
    "completed",
    [
        _Completed(returncode=7, stderr=b"Could not resolve host"),
        _Completed(stdout="не JSON".encode("utf-8")),
        _Completed(stdout=json.dumps({"bad": "payload"}).encode("utf-8")),
        _Completed(stdout=json.dumps({"href": ""}).encode("utf-8")),
    ],
    ids=["curl_error", "invalid_json", "no_href", "empty_href"],
)
def test_resolve_failures_raise_unavailable(monkeypatch, completed):
    """Ошибки curl и некорректный ответ API — недоступность источника (tasks.md 1.1)."""
    _patch_run(monkeypatch, lambda _command: completed)
    with pytest.raises(PriceSourceUnavailable):
        resolve_download_url()


def test_download_creates_temp_file_with_content(monkeypatch, tmp_path: Path):
    """Скачивание во временный каталог, таймаут-флаги переданы (tasks.md 1.2)."""
    content = DEFAULT_PRICES_PATH.read_bytes()

    def handler(command):
        if "-o" in command:  # шаг скачивания: записать содержимое по пути из аргументов
            Path(command[command.index("-o") + 1]).write_bytes(content)
            return _Completed()
        return _Completed(stdout=json.dumps({"href": DOWNLOAD_URL}).encode("utf-8"))

    commands = _patch_run(monkeypatch, handler)
    path = download_price_file()
    try:
        download_command = next(command for command in commands if "-o" in command)
        assert path.exists()
        assert path.suffix == ".xlsx"
        assert path.read_bytes() == content
        assert "-fsS" in download_command and "-L" in download_command
        assert "--connect-timeout" in download_command and "--max-time" in download_command
        assert DOWNLOAD_URL in download_command
    finally:
        path.unlink(missing_ok=True)


def test_download_failure_removes_temp_file(monkeypatch):
    """Ошибка curl на шаге скачивания: временный файл удалён, недоступность (tasks.md 1.2)."""
    _patch_run(
        monkeypatch,
        lambda command: _Completed()
        if "-o" not in command
        else _Completed(returncode=22, stderr=b"HTTP 404"),
    )
    before = set(Path(tempfile.gettempdir()).glob("prices_*.xlsx"))
    with pytest.raises(PriceSourceUnavailable):
        download_price_file()
    new_leftovers = set(Path(tempfile.gettempdir()).glob("prices_*.xlsx")) - before
    assert not new_leftovers


def test_get_price_data_disk_success(monkeypatch, tmp_path: Path, price_data: PriceData):
    """Ветка 1: Диск доступен — цены с Диска, без пометок, временный файл удалён (tasks.md 1.3)."""
    saved = tmp_path / "downloaded.xlsx"
    saved.write_bytes(DEFAULT_PRICES_PATH.read_bytes())
    monkeypatch.setattr(price_source, "download_price_file", lambda *_a: saved)

    result = get_price_data()

    assert isinstance(result, PriceSourceResult)
    assert result.price_data is not None
    assert result.price_data.equipment == price_data.equipment
    assert result.price_data.options == price_data.options
    assert result.load_error is None
    assert result.fallback_notice is None
    assert not saved.exists()  # удаление в finally (tasks.md 1.3)


def test_get_price_data_invalid_downloaded_no_fallback(monkeypatch, tmp_path: Path):
    """Ветка 2: скачанный файл невалиден — явная ошибка БЕЗ fallback (design, решение 6)."""
    saved = tmp_path / "downloaded.xlsx"
    saved.write_bytes("не xlsx, а произвольные данные".encode("utf-8"))
    monkeypatch.setattr(price_source, "download_price_file", lambda *_a: saved)

    result = get_price_data()

    assert result.price_data is None
    assert result.load_error is not None and "не прошёл проверку" in result.load_error
    assert result.fallback_notice is None


def test_get_price_data_unavailable_with_local_fallback(monkeypatch, price_data: PriceData):
    """Ветка 3: Диск недоступен, локальный файл есть — fallback с пометкой (tasks.md 1.3)."""

    def broken_download(*_a):
        raise PriceSourceUnavailable("curl завершился с кодом 6: не удалось разрешить имя")

    monkeypatch.setattr(price_source, "download_price_file", broken_download)

    result = get_price_data()

    assert result.price_data == price_data  # локальный data/prices_demo.xlsx
    assert result.fallback_notice == FALLBACK_NOTICE
    assert result.load_error is None


def test_get_price_data_unavailable_without_local(monkeypatch, tmp_path: Path):
    """Ветка 4: Диск недоступен, локального нет — ошибка R-06, расчёт недоступен (tasks.md 1.3)."""

    def broken_download(*_a):
        raise PriceSourceUnavailable("сеть недоступна")

    monkeypatch.setattr(price_source, "download_price_file", broken_download)
    monkeypatch.setattr(price_source, "DEFAULT_PRICES_PATH", tmp_path / "missing.xlsx")

    result = get_price_data()

    assert result.price_data is None
    assert result.load_error is not None
    assert "Яндекс Диска" in result.load_error and "не найден" in result.load_error
    assert result.fallback_notice is None
