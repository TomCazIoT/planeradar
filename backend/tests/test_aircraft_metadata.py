"""Tests de l'import de la base aéronefs (sans réseau)."""

from pathlib import Path

import pytest

from apps.tracking import aircraft_metadata as service
from apps.tracking.models import Aircraft, AircraftMetadata

pytestmark = pytest.mark.django_db

HEADER = "'icao24','manufacturerName','model','registration','typecode'\n"
ROWS = (
    "'abc123','Robin','DR.400, 160','F-GGJH','DR40'\n"
    "'def456','','','American Airlines',''\n"
    "'','','','',''\n"
    "'1234','','','',''\n"
)


def write_csv(tmp_path: Path, content: str) -> Path:
    path = tmp_path / "aircraft.csv"
    path.write_text(content, encoding="utf-8")
    return path


class FakeResponse:
    def __init__(self, status_code: int, content: bytes = b"") -> None:
        self.status_code = status_code
        self.content = content
        self.headers = {"ETag": '"v1"'}

    def __enter__(self):
        return self

    def __exit__(self, *args) -> None:
        pass

    def raise_for_status(self) -> None:
        pass

    def iter_content(self, chunk_size: int):
        yield self.content


def test_import_ignores_invalid_rows_and_too_long_values(tmp_path: Path) -> None:
    report = service.import_file(write_csv(tmp_path, HEADER + ROWS))

    assert (report.stored, report.skipped_rows, report.ignored_values) == (2, 2, 1)
    assert AircraftMetadata.objects.get(icao24="abc123").model == "DR.400, 160"
    assert AircraftMetadata.objects.get(icao24="def456").registration == ""


def test_import_updates_aircraft_already_seen(tmp_path: Path) -> None:
    Aircraft.objects.create(icao24="abc123")

    service.import_file(write_csv(tmp_path, HEADER + ROWS))

    aircraft = Aircraft.objects.get(icao24="abc123")
    assert (aircraft.manufacturer, aircraft.model) == ("Robin", "DR.400, 160")
    assert (aircraft.registration, aircraft.aircraft_type) == ("F-GGJH", "DR40")


@pytest.mark.parametrize("content", ['"icao24","model"\n"abc123","A320"\n', HEADER])
def test_import_rejects_unusable_file(tmp_path: Path, content: str) -> None:
    with pytest.raises(service.AircraftDatabaseError):
        service.import_file(write_csv(tmp_path, content))


def test_unchanged_file_is_not_imported_again(monkeypatch, clear_cache) -> None:
    sent_headers = []
    responses = [FakeResponse(200, (HEADER + ROWS).encode()), FakeResponse(304)]

    def fake_get(url, headers, **kwargs):
        sent_headers.append(headers)
        return responses.pop(0)

    monkeypatch.setattr(service.requests, "get", fake_get)

    assert service.import_from_url("https://example.test/db.csv").stored == 2
    assert service.import_from_url("https://example.test/db.csv").unchanged
    assert "If-None-Match" not in sent_headers[0]
    assert sent_headers[1]["If-None-Match"] == '"v1"'
