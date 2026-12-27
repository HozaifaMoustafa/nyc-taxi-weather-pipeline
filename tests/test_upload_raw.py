"""Tests for src/upload_raw.py and src/setup_databricks.py with a fake Databricks."""

import logging
from types import SimpleNamespace

import pytest

import setup_databricks
import upload_raw


class FakeFiles:
    def __init__(self):
        self.stored, self.lose_bytes = {}, 0

    def upload(self, path, content, overwrite):
        assert overwrite
        data = content.read()
        self.stored[path] = data[: len(data) - self.lose_bytes]

    def get_metadata(self, path):
        return SimpleNamespace(content_length=len(self.stored[path]))


@pytest.fixture
def cloud(monkeypatch, tmp_path):
    files = FakeFiles()
    monkeypatch.setattr(upload_raw, "WorkspaceClient", lambda: SimpleNamespace(files=files))
    monkeypatch.setenv("DATABRICKS_HOST", "https://example.com")
    monkeypatch.setattr("sys.argv", ["upload_raw.py", "--year", "2026", "--month", "9"])
    monkeypatch.chdir(tmp_path)
    for file in upload_raw.raw_files(2026, 9):
        path = upload_raw.LOCAL / file
        path.parent.mkdir(parents=True)
        path.write_bytes(b"content of " + path.name.encode())
    return files


def test_cloud_has_the_same_folders_and_bytes(cloud):
    upload_raw.main()
    upload_raw.main()  # safe to rerun
    assert len(cloud.stored) == 3
    trips = "/Volumes/taxi_weather/raw/files/yellow/year=2026/month=09/yellow_tripdata_2026-09.parquet"
    assert cloud.stored[trips] == b"content of yellow_tripdata_2026-09.parquet"


def test_half_a_file_is_noticed(cloud):
    cloud.lose_bytes = 1
    with pytest.raises(SystemExit) as stop:
        upload_raw.main()
    assert stop.value.code == 1


def test_missing_file_uploads_nothing(cloud):
    (upload_raw.LOCAL / upload_raw.raw_files(2026, 9)[2]).unlink()
    with pytest.raises(SystemExit) as stop:
        upload_raw.main()
    assert stop.value.code == 1
    assert cloud.stored == {}


def test_without_databricks_the_step_is_skipped(cloud, monkeypatch):
    monkeypatch.setenv("DATABRICKS_HOST", "")
    with pytest.raises(SystemExit) as stop:
        upload_raw.main()
    assert stop.value.code == upload_raw.NOT_CONFIGURED


def test_signed_links_of_the_library_stay_out_of_the_log(cloud):
    upload_raw.main()
    assert not logging.getLogger("databricks.sdk.mixins.files_utils").isEnabledFor(logging.WARNING)


def test_setup_file_is_split_into_safe_statements():
    found = setup_databricks.statements(setup_databricks.SETUP_SQL.read_text())
    assert len(found) == 3
    assert all(" IF NOT EXISTS " in statement for statement in found)
