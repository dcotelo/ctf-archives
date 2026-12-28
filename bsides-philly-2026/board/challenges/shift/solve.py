"""Player path: unhide the veryHidden sheet and read it."""
from __future__ import annotations

from pathlib import Path

import openpyxl


def solve(files: list[Path], known: dict[str, str]) -> str:
    wb = openpyxl.load_workbook(files[0])
    hidden = [ws for ws in wb.worksheets if ws.sheet_state == "veryHidden"]
    assert len(hidden) == 1
    for row in hidden[0].iter_rows(values_only=True):
        for cell in row:
            if isinstance(cell, str) and cell.startswith(known["_prefix"] + "{"):
                return cell
    raise LookupError("no flag on the hidden sheet")
