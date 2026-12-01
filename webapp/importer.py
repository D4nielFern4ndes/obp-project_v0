"""Read the visitor's own orders from a spreadsheet (CSV or Excel) and turn them into an instance.

Expected layout, one row per item to pick:

    commande | allée | côté | emplacement
    C-001    | 3     | G    | 14

* ``commande``: any identifier; the rows of the same order are grouped.
* ``allée``: 1 = the aisle next to the depot.
* ``côté``: G / D (gauche / droite, or L / R); optional, G when missing.
* ``emplacement``: counted from the front of the aisle, 1 = closest to the depot.

Column names are matched without accents or case, in French or English.
"""
from __future__ import annotations

import io
import json
import unicodedata
from dataclasses import asdict
from typing import Any, Dict, List, Optional, Tuple

import pandas as pd

from obp.geometry import Warehouse

from .i18n import is_en, t

ALIASES = {
    "order": ("commande", "commandes", "order", "orders", "order_id", "id_commande", "n_commande", "numero_commande"),
    "aisle": ("allee", "allees", "aisle", "rangee", "travee"),
    "side": ("cote", "side", "face"),
    "slot": ("emplacement", "position", "slot", "location", "niveau_emplacement", "case"),
}
LEFT = {"g", "gauche", "l", "left", "0", "1g"}
RIGHT = {"d", "droite", "r", "right", "1", "1d"}


class ImportProblem(ValueError):
    """A readable message for the visitor."""


def _norm(s: Any) -> str:
    s = unicodedata.normalize("NFKD", str(s)).encode("ascii", "ignore").decode().strip().lower()
    return s.replace(" ", "_").replace("-", "_").replace("°", "")


def read_table(name: str, data: bytes) -> pd.DataFrame:
    """CSV (comma, semicolon or tab) or Excel (first sheet)."""
    low = name.lower()
    if low.endswith((".xlsx", ".xlsm", ".xls")):
        try:
            return pd.read_excel(io.BytesIO(data), sheet_name=0)
        except Exception as exc:
            raise ImportProblem(t(f"Le fichier Excel ne peut pas être lu ({exc}).",
                                  f"The Excel file cannot be read ({exc}).")) from exc
    text = None
    for enc in ("utf-8-sig", "cp1252", "latin-1"):
        try:
            text = data.decode(enc)
            break
        except UnicodeDecodeError:
            continue
    if text is None:
        raise ImportProblem(t("Le fichier n’est pas un texte lisible : enregistrez-le en CSV (UTF-8) ou en Excel.",
                              "The file is not readable text: save it as CSV (UTF-8) or Excel."))
    try:
        return pd.read_csv(io.StringIO(text), sep=None, engine="python")
    except Exception as exc:
        raise ImportProblem(t(f"Le fichier CSV ne peut pas être lu ({exc}).",
                              f"The CSV file cannot be read ({exc}).")) from exc


def map_columns(df: pd.DataFrame) -> Dict[str, Optional[str]]:
    found: Dict[str, Optional[str]] = {}
    normed = {_norm(c): c for c in df.columns}
    for key, names in ALIASES.items():
        found[key] = next((normed[n] for n in names if n in normed), None)
    missing = [k for k in ("order", "aisle", "slot") if found[k] is None]
    if missing:
        label = ({"order": "order", "aisle": "aisle", "slot": "location"} if is_en()
                 else {"order": "commande", "aisle": "allée", "slot": "emplacement"})
        names = ", ".join(t(f"« {label[m]} »", f"“{label[m]}”") for m in missing)
        cols = ", ".join(map(str, df.columns))
        raise ImportProblem(t(f"Colonnes introuvables : {names}. Colonnes du fichier : {cols}. "
                              "Téléchargez le modèle pour voir le format attendu.",
                              f"Columns not found: {names}. Columns in the file: {cols}. "
                              "Download the template to see the expected format."))
    return found


def parse_orders(df: pd.DataFrame) -> Tuple[List[str], List[List[Tuple[int, int, int]]], Dict[str, Any]]:
    """Return order ids, the (aisle, side, slot) lines of each order (1-based aisle and slot) and statistics."""
    cols = map_columns(df)
    sub = df[[c for c in cols.values() if c]].copy()
    sub.columns = [k for k, c in cols.items() if c]
    sub = sub.dropna(how="all")
    bad: List[int] = []
    lines: Dict[str, List[Tuple[int, int, int]]] = {}
    for i, r in sub.iterrows():
        try:
            order = str(r["order"]).strip()
            if order in ("", "nan"):
                raise ValueError
            aisle = int(float(r["aisle"]))
            slot = int(float(r["slot"]))
            side_raw = _norm(r["side"]) if "side" in sub.columns and pd.notna(r["side"]) else "g"
            if side_raw in LEFT:
                side = 0
            elif side_raw in RIGHT:
                side = 1
            else:
                raise ValueError
            if aisle < 1 or slot < 1:
                raise ValueError
        except (ValueError, TypeError):
            bad.append(int(i) + 2)                       # spreadsheet row number (header = row 1)
            continue
        lines.setdefault(order, []).append((aisle, side, slot))
    if bad:
        shown = ", ".join(map(str, bad[:8])) + (" …" if len(bad) > 8 else "")
        raise ImportProblem(t(f"{len(bad)} ligne(s) illisible(s) (lignes {shown}) : vérifiez que l’allée et "
                              "l’emplacement sont des nombres entiers ≥ 1 et que le côté vaut G ou D.",
                              f"{len(bad)} unreadable row(s) (rows {shown}): check that the aisle and the "
                              "location are whole numbers ≥ 1 and that the side is L or R."))
    if not lines:
        raise ImportProblem(t("Le fichier ne contient aucune ligne de commande.",
                              "The file contains no order line."))
    ids = list(lines)
    orders = [lines[o] for o in ids]
    sizes = [len(set(o)) for o in orders]
    stats = dict(n=len(ids), rows=len(sub), items=sum(sizes), max_size=max(sizes),
                 max_aisle=max(a for o in orders for a, _, _ in o), max_slot=max(s for o in orders for _, _, s in o),
                 duplicates=len(sub) - sum(sizes))
    return ids, orders, stats


def to_instance_json(name: str, ids: List[str], orders: List[List[Tuple[int, int, int]]], C: int,
                     aisles: int, slots: int) -> str:
    """Instance file (same format as the app's JSON export) built from the parsed orders."""
    wh = Warehouse(n_aisles=aisles, slots_per_side=slots)
    locs = [sorted({(a - 1) * 2 * slots + side * slots + (s - 1) for a, side, s in o}) for o in orders]
    return json.dumps({"name": name, "demand": "IMPORT", "C": int(C), "seed": "import",
                       "warehouse": asdict(wh), "orders": locs, "order_ids": ids})


def template_csv() -> bytes:
    rows = [("C-001", 2, "G", 14), ("C-001", 2, "D", 30), ("C-001", 5, "G", 8),
            ("C-002", 1, "D", 3), ("C-002", 4, "G", 41), ("C-002", 4, "G", 42), ("C-002", 9, "D", 17),
            ("C-003", 3, "D", 22), ("C-003", 7, "G", 5)]
    if is_en():
        rows = [(o, a, {"G": "L", "D": "R"}[s], k) for o, a, s, k in rows]
    cols = ["order", "aisle", "side", "location"] if is_en() else ["commande", "allée", "côté", "emplacement"]
    df = pd.DataFrame(rows, columns=cols)
    return df.to_csv(index=False, sep=";").encode("utf-8-sig")
