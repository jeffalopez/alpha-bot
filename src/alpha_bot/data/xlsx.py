"""Minimal, dependency-free .xlsx reader (zipfile + ElementTree).

Only what research downloads need: every sheet as a DataFrame of raw cell values, the first
row as the header. Numbers become floats, shared and inline strings become str, empty cells
NaN. Formulas are read through their cached values. No styles, dates stay as Excel serials
(the callers here use yyyymm integers anyway).
"""
from __future__ import annotations

import io
import re
import zipfile
from pathlib import Path
from xml.etree import ElementTree as ET

import numpy as np
import pandas as pd

_NS = {"m": "http://schemas.openxmlformats.org/spreadsheetml/2006/main",
       "r": "http://schemas.openxmlformats.org/officeDocument/2006/relationships",
       "pr": "http://schemas.openxmlformats.org/package/2006/relationships"}
_REF = re.compile(r"([A-Z]+)(\d+)")


def _col_index(letters: str) -> int:
    n = 0
    for ch in letters:
        n = n * 26 + (ord(ch) - 64)
    return n - 1


def _shared_strings(z: zipfile.ZipFile) -> list[str]:
    if "xl/sharedStrings.xml" not in z.namelist():
        return []
    root = ET.fromstring(z.read("xl/sharedStrings.xml"))
    return ["".join(t.text or "" for t in si.iter(f"{{{_NS['m']}}}t")) for si in root.findall("m:si", _NS)]


def _sheet_paths(z: zipfile.ZipFile) -> dict[str, str]:
    wb = ET.fromstring(z.read("xl/workbook.xml"))
    rels = ET.fromstring(z.read("xl/_rels/workbook.xml.rels"))
    target = {r.get("Id"): r.get("Target") for r in rels.findall("pr:Relationship", _NS)}
    out = {}
    for s in wb.find("m:sheets", _NS):
        t = target[s.get(f"{{{_NS['r']}}}id")]
        out[s.get("name")] = t.lstrip("/") if t.startswith("/") else f"xl/{t}"
    return out


def _cell_value(c: ET.Element, strings: list[str]) -> object:
    t = c.get("t")
    if t == "inlineStr":
        return "".join(x.text or "" for x in c.iter(f"{{{_NS['m']}}}t"))
    v = c.find("m:v", _NS)
    if v is None or v.text is None:
        return np.nan
    if t == "s":
        return strings[int(v.text)]
    if t in ("str", "e"):
        return v.text
    if t == "b":
        return float(v.text)
    try:
        return float(v.text)
    except ValueError:
        return v.text


def read_xlsx(source: Path | str | bytes) -> dict[str, pd.DataFrame]:
    """sheet name → DataFrame (first row = header)."""
    data = source if isinstance(source, bytes) else Path(source).read_bytes()
    z = zipfile.ZipFile(io.BytesIO(data))
    strings = _shared_strings(z)
    out: dict[str, pd.DataFrame] = {}
    for name, path in _sheet_paths(z).items():
        root = ET.fromstring(z.read(path))
        rows: dict[int, dict[int, object]] = {}
        for r in root.iter(f"{{{_NS['m']}}}row"):
            for c in r.findall("m:c", _NS):
                m = _REF.match(c.get("r", ""))
                if not m:
                    continue
                rows.setdefault(int(m.group(2)), {})[_col_index(m.group(1))] = _cell_value(c, strings)
        if not rows:
            out[name] = pd.DataFrame()
            continue
        ncol = max(max(r) for r in rows.values() if r) + 1
        keys = sorted(rows)
        grid = [[rows[k].get(j, np.nan) for j in range(ncol)] for k in keys]
        header = [str(h).strip() if isinstance(h, str) else (f"col{j}" if pd.isna(h) else str(h))
                  for j, h in enumerate(grid[0])]
        out[name] = pd.DataFrame(grid[1:], columns=header)
    return out
