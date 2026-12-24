"""Add one row to the applications tracker, and only after you confirm it.

Two steps on purpose. preview() returns the exact row and a fingerprint of the file.
write() needs that fingerprint back, so nothing is written if the file changed in between.
"""
import hashlib
import os
import re
import shutil
from dataclasses import dataclass
from datetime import datetime
from pathlib import Path


class TrackerError(ValueError):
    pass


@dataclass
class Preview:
    row: str
    number: int
    after_line: int
    fingerprint: str
    same_company: list


def _read(path):
    # newline="" keeps the file's own line endings
    with open(path, encoding="utf-8", newline="") as f:
        return f.read()


def _cells(line):
    return [c.strip() for c in re.split(r"(?<!\\)\|", line.strip().strip("|"))]


def _tables(lines):
    """Yield (column names, index of last row, row indexes) for tables that start with '#'."""
    i = 0
    while i < len(lines) - 1:
        if lines[i].startswith("|") and re.match(r"^\|[\s:|-]+\|?\s*$", lines[i + 1]):
            end = i + 1
            while end + 1 < len(lines) and lines[end + 1].startswith("|"):
                end += 1
            names = [c.lower() for c in _cells(lines[i])]
            if names[0] == "#":
                yield names, end, list(range(i + 2, end + 1))
            i = end
        i += 1


def _safe(value):
    return re.sub(r"\s+", " ", str(value)).replace("|", "\\|").strip() or "—"


def preview(path, values):
    """values uses the column names in lower case, for example {"company": "Acme"}."""
    path = Path(path)
    if not path.exists():
        raise TrackerError(f"There is no tracker file at {path}.")
    text = _read(path)
    lines = text.splitlines()
    tables = list(_tables(lines))
    if not tables:
        raise TrackerError("The tracker has no table that starts with a # column.")
    numbers, same = [], []
    for names, _, rows in tables:
        for r in rows:
            cells = _cells(lines[r])
            if cells and cells[0].isdigit():
                numbers.append(int(cells[0]))
            if "company" in names and len(cells) > names.index("company"):
                there, new = cells[names.index("company")].lower(), values.get("company", "").lower()
                if new and (new in there or there in new) and there not in ("", "—"):
                    same.append(lines[r])
    # the table that holds the highest number is the one being used now
    def newest(table):
        found = [int(_cells(lines[r])[0]) for r in table[2] if _cells(lines[r])[0].isdigit()]
        return max(found, default=0)
    names, end, _ = max(tables, key=newest)
    number = max(numbers, default=0) + 1
    row = "| " + " | ".join(str(number) if n == "#" else _safe(values.get(n, "")) for n in names) + " |"
    return Preview(row, number, end, hashlib.sha256(text.encode("utf-8")).hexdigest(), same)


def write(path, values, fingerprint):
    path = Path(path)
    p = preview(path, values)
    if p.fingerprint != fingerprint:
        raise TrackerError("The tracker changed since the preview. Look at the new preview and confirm again.")
    text = _read(path)
    newline = "\r\n" if "\r\n" in text else "\n"
    lines = text.splitlines(keepends=True)
    if not lines[p.after_line].endswith(("\n", "\r")):
        lines[p.after_line] += newline
    lines.insert(p.after_line + 1, p.row + newline)
    backup = path.with_name(f"{path.stem}.backup-{datetime.now():%Y%m%d-%H%M%S-%f}{path.suffix}")
    shutil.copy2(path, backup)
    temp = path.with_name(path.name + ".tmp")
    with open(temp, "w", encoding="utf-8", newline="") as f:
        f.write("".join(lines))
    os.replace(temp, path)      # all or nothing, never a half written file
    return p.row, backup
