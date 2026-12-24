import pytest

from builder.tracker import TrackerError, preview, write

TEXT = """# Tracker

| # | Date applied | Company | Role |
|---|---|---|---|
| 1 | 2026-11-10 | Beta | Tester |
| 2 | 2026-11-11 | Acme Oy | Developer |

## Notes

| Key | Meaning |
|---|---|
| x | y |
"""
NEW = {"company": "Gamma", "role": "Dev | Ops", "date applied": "2026-12-24"}


@pytest.fixture
def file(tmp_path):
    path = tmp_path / "tracker.md"
    path.write_bytes(TEXT.encode())
    return path


def test_preview_does_not_touch_the_file(file):
    p = preview(file, NEW)
    assert p.row == "| 3 | 2026-12-24 | Gamma | Dev \\| Ops |"
    assert file.read_bytes() == TEXT.encode()


def test_write_adds_one_row_and_keeps_a_backup(file):
    row, backup = write(file, NEW, preview(file, NEW).fingerprint)
    before, after = TEXT.splitlines(), file.read_text(encoding="utf-8").splitlines()
    assert after == before[:6] + [row] + before[6:]
    assert backup.read_bytes() == TEXT.encode()


def test_changed_file_is_not_written(file):
    p = preview(file, NEW)
    file.write_text(TEXT + "edited by hand\n", encoding="utf-8")
    with pytest.raises(TrackerError, match="changed"):
        write(file, NEW, p.fingerprint)
    assert "Gamma" not in file.read_text(encoding="utf-8")


def test_same_company_is_shown(file):
    assert "Acme Oy" in preview(file, {"company": "Acme"}).same_company[0]


def test_windows_line_endings_stay(file):
    file.write_bytes(TEXT.replace("\n", "\r\n").encode())
    write(file, NEW, preview(file, NEW).fingerprint)
    raw = file.read_bytes()
    assert raw.count(b"\n") == raw.count(b"\r\n")


def test_missing_file(tmp_path):
    with pytest.raises(TrackerError):
        preview(tmp_path / "none.md", NEW)
