from datetime import date

import archive_floorsheet as af


def _touch(dir_, name):
    p = dir_ / name
    p.write_text("x")
    return p


def test_find_archivable_files_groups_by_month_and_respects_cutoff(tmp_path, monkeypatch):
    monkeypatch.setattr(af, "FLOORSHEET_DIR", tmp_path)

    _touch(tmp_path, "floorsheet_2026-01-05.csv")
    _touch(tmp_path, "floorsheet_2026-01-06.parquet")
    _touch(tmp_path, "floorsheet_2026-02-01.csv")
    _touch(tmp_path, "floorsheet_2026-03-01.csv")  # newer than cutoff, excluded
    _touch(tmp_path, "not_a_floorsheet_file.txt")  # ignored

    by_month = af.find_archivable_files(cutoff=date(2026, 2, 15))

    assert set(by_month.keys()) == {"2026-01", "2026-02"}
    assert len(by_month["2026-01"]) == 2
    assert len(by_month["2026-02"]) == 1


def test_manifest_round_trip(tmp_path, monkeypatch):
    manifest_path = tmp_path / "floorsheet_archive_manifest.json"
    monkeypatch.setattr(af, "MANIFEST_PATH", manifest_path)

    data = {"2026-01": {"release_tag": "floorsheet-2026-01", "asset_name": "floorsheet-2026-01.parquet",
                         "dates": ["2026-01-05", "2026-01-06"]}}
    af.save_manifest(data)
    assert af.load_manifest() == data


def test_load_manifest_missing_file_returns_empty_dict(tmp_path, monkeypatch):
    monkeypatch.setattr(af, "MANIFEST_PATH", tmp_path / "does-not-exist.json")
    assert af.load_manifest() == {}
