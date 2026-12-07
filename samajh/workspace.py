"""The workspace: every file the user adds, turned into clean, linked tables.

Raw files are kept untouched; tables are rebuilt from them plus the user's
decisions, so every step can be explained, exported and undone.
"""
from __future__ import annotations

import atexit
import io
import re
import shutil
import tempfile
from dataclasses import dataclass, field
from pathlib import Path

import duckdb
import pandas as pd

from .cleaning import (Step, canonical, column_role, convert_types, extreme_mask, find_issues,
                       tidy_headers)

MONTHS = ("january february march april may june july august september october "
          "november december jan feb mar apr jun jul aug sep sept oct nov dec").split()
NAME_NOISE = re.compile(r"(?i)(^|[_\-\s.])(" + "|".join(MONTHS) + r"|q[1-4]|fy\d{2,4}|\d{1,4})(?=$|[_\-\s.])")
MAX_ROWS = 5_000_000


@dataclass
class Source:
    file: str            # original file name
    sheet: str | None    # Excel sheet name
    df: pd.DataFrame     # as read, after header tidy
    digest: str = ""     # fingerprint of the file's bytes


@dataclass
class Link:
    id: str
    left: str            # many side (e.g. Sales)
    left_col: str
    right: str           # one side / lookup (e.g. Customers)
    right_col: str
    coverage: float      # share of left rows that find a match
    unmatched: int
    confirmed: bool = False

    def to_dict(self):
        return {"id": self.id, "left": self.left, "left_col": self.left_col,
                "right": self.right, "right_col": self.right_col,
                "coverage": round(self.coverage, 4), "unmatched": self.unmatched,
                "confirmed": self.confirmed}


def table_name_from_file(stem: str) -> str:
    name = stem
    for _ in range(3):
        name = NAME_NOISE.sub("", name)
    name = re.sub(r"[_\-\s.]+", " ", name).strip()
    return name.title().replace(" ", "_") if name else stem


def read_any(path: Path) -> list[tuple[str | None, pd.DataFrame]]:
    """Read a CSV/TXT/Excel file into one or more DataFrames (one per sheet)."""
    suffix = path.suffix.lower()
    if suffix in (".xlsx", ".xlsm", ".xls"):
        sheets = pd.read_excel(path, sheet_name=None)
        return [(name, df) for name, df in sheets.items() if not df.dropna(how="all").empty]
    if suffix == ".parquet":
        return [(None, pd.read_parquet(path))]
    # CSV / TXT: DuckDB finds the delimiter and header; every value is read as text so that
    # Samajh (not the reader) decides about numbers and dates, and can ask when dates are ambiguous.
    last_err = None
    for enc in ("utf-8", "utf-16", "latin-1"):
        try:
            with duckdb.connect() as con:
                has_header, delim = con.execute(
                    "SELECT HasHeader, Delimiter FROM sniff_csv(?, encoding = ?)", [str(path), enc]).fetchall()[0]
            if not has_header:
                raise NoHeader(path.name)
            with duckdb.connect() as con:
                df = con.read_csv(str(path), encoding=enc, all_varchar=True, header=True, delimiter=delim).df()
            return [(None, df)]
        except NoHeader:
            raise
        except Exception as e:  # noqa: BLE001 - try the next encoding
            last_err = e
    try:
        return [(None, pd.read_csv(path, sep=None, engine="python", encoding="latin-1", dtype=str))]
    except Exception:  # noqa: BLE001
        raise ValueError(f"Could not read {path.name}: {last_err}") from last_err


class NoHeader(Exception):
    pass


class Workspace:
    def __init__(self):
        self.dir = Path(tempfile.mkdtemp(prefix="samajh_"))
        atexit.register(shutil.rmtree, self.dir, True)  # temporary copies are removed when Samajh closes
        self.sources: list[Source] = []
        self.date_order: dict[tuple[str, str], str] = {}   # (table, col) -> dayfirst|monthfirst
        self.dedupe: set[str] = set()                      # tables where repeats were removed
        self.drop_extremes: set[tuple[str, str]] = set()   # (table, column) where extreme values were removed
        self.dismissed: set[str] = set()                   # issue keys the user accepted
        self.confirmed_links: set[str] = set()
        self.tables: dict[str, pd.DataFrame] = {}
        self.table_sources: dict[str, list[str]] = {}
        self.steps: list[Step] = []
        self.links: list[Link] = []
        self.errors: list[str] = []
        self.notes: list[str] = []

    # ------------------------------------------------------------------ files
    def add_file(self, filename: str, data: bytes):
        import hashlib
        safe = Path(filename).name
        digest = hashlib.sha256(data).hexdigest()
        same_name = [s for s in self.sources if s.file == safe]
        if same_name and all(s.digest == digest for s in same_name):
            self.notes.append(f"{safe} was already added, so it was not added twice.")
            return
        if same_name:   # a newer version of a file we already have: replace it
            self.sources = [s for s in self.sources if s.file != safe]
            self.notes.append(f"{safe} was replaced with the new version you added.")
        p = self.dir / f"{len(self.sources):03d}_{safe}"
        p.write_bytes(data)
        try:
            sheets = read_any(p)
        except NoHeader:
            self.errors.append(f"{safe}: the first row looks like data, not column names, so this file was skipped. "
                               "Add a header row (column names) and add the file again.")
            return
        except Exception as e:  # noqa: BLE001
            self.errors.append(f"{safe}: could not be read ({e}). Is it a CSV or Excel file?")
            return
        try:
            for sheet, df in sheets:
                if len(df) > MAX_ROWS:
                    self.errors.append(f"{safe}: has {len(df):,} rows; only the first {MAX_ROWS:,} are used in this version.")
                    df = df.head(MAX_ROWS)
                df, _ = tidy_headers(df, safe)
                if sum(bool(re.fullmatch(r"[-\d.,/: ]+", str(c) or "")) for c in df.columns) >= max(1, len(df.columns) / 2):
                    self.errors.append(f"{safe}{' [' + str(sheet) + ']' if sheet else ''}: the first row looks like data, not "
                                       "column names, so it was skipped. Add a header row and add the file again.")
                    continue
                self.sources.append(Source(safe, sheet, df, digest))
        except Exception as e:  # noqa: BLE001
            self.errors.append(f"{safe}: could not be read ({e}). Is it a CSV or Excel file?")

    def reset(self):
        shutil.rmtree(self.dir, ignore_errors=True)
        self.__init__()

    # ---------------------------------------------------------------- rebuild
    def rebuild(self):
        """Group sources into tables, clean them, and look for links."""
        self.tables, self.table_sources, self.steps = {}, {}, []
        groups: dict[tuple, list[Source]] = {}
        for s in self.sources:
            key = tuple(sorted(canonical(c) for c in s.df.columns))
            groups.setdefault(key, []).append(s)

        used_names: set[str] = set()
        for key, srcs in groups.items():
            if len(srcs) == 1:
                s = srcs[0]
                stem = Path(s.file).stem
                name = (f"{stem}_{s.sheet}" if s.sheet and _sheet_count(self.sources, s.file) > 1 else stem)
                name = re.sub(r"[^A-Za-z0-9_]+", "_", name).strip("_") or "Table"
            else:
                name = table_name_from_file(Path(srcs[0].file).stem)
            base, n = name, 1
            while name in used_names:
                n += 1
                name = f"{base}_{n}"
            used_names.add(name)

            if len(srcs) == 1:
                df = srcs[0].df.copy()
            else:
                # align columns by canonical name to the most common spelling
                from collections import Counter
                votes = Counter(c for s in srcs for c in s.df.columns)
                first = {}
                for c, _ in votes.most_common():
                    first.setdefault(canonical(c), c)
                parts = []
                for s in srcs:
                    part = s.df.rename(columns={c: first[canonical(c)] for c in s.df.columns})
                    part = part.assign(source_file=s.file + (f" [{s.sheet}]" if s.sheet else ""))
                    parts.append(part)
                df = pd.concat(parts, ignore_index=True)
                self.steps.append(Step(name, f"Combined {len(srcs)} files with the same columns into one table "
                                             f"(a “source_file” column says where each row came from).",
                                       "df = pd.concat([pd.read_csv(f).assign(source_file=f) for f in files], ignore_index=True)"))
            self.table_sources[name] = [s.file + (f" [{s.sheet}]" if s.sheet else "") for s in srcs]

            orders = {c: o for (t, c), o in self.date_order.items() if t == name}
            df, steps = convert_types(df, name, orders)
            self.steps.extend(steps)
            if name in self.dedupe:
                before = len(df)
                df = df.drop_duplicates().reset_index(drop=True)
                self.steps.append(Step(name, f"Removed {before - len(df):,} repeated rows (you chose this).",
                                       "df = df.drop_duplicates()"))
            for (t_, col) in sorted(self.drop_extremes):
                if t_ == name and col in df.columns:
                    m = extreme_mask(df[col])
                    df = df[~m].reset_index(drop=True)
                    self.steps.append(Step(name, f"Removed {int(m.sum()):,} rows with extreme “{col}” values (you chose this).",
                                           f"q1, q3 = df[{col!r}].quantile([.25, .75]); iqr = q3 - q1\n"
                                           f"df = df[df[{col!r}].between(q1 - 6 * iqr, q3 + 6 * iqr) | df[{col!r}].isna()]"))
            for st in find_issues(df, name):
                key = _issue_key(st)
                if (key in self.dismissed or (st.action.get("type") == "remove_duplicates" and name in self.dedupe)
                        or (st.action.get("type") == "outliers" and (name, st.action.get("column")) in self.drop_extremes)):
                    continue
                self.steps.append(st)
            self.tables[name] = df
        self._find_links()

    def _find_links(self):
        old = {l.id for l in self.links if l.confirmed} | self.confirmed_links
        self.links = []
        names = list(self.tables)
        for a in names:
            for b in names:
                if a == b:
                    continue
                for ca in self.tables[a].columns:
                    for cb in self.tables[b].columns:
                        if not _keyish_pair(ca, cb):
                            continue
                        link = _evaluate_link(a, self.tables[a][ca], b, self.tables[b][cb], ca, cb)
                        if link:
                            link.confirmed = link.id in old
                            self.links.append(link)
        # keep the best link per table pair
        best: dict[tuple, Link] = {}
        for l in self.links:
            k = (l.left, l.right)
            if k not in best or l.coverage > best[k].coverage:
                best[k] = l
        self.links = sorted(best.values(), key=lambda l: -l.coverage)

    # ---------------------------------------------------------------- actions
    def act(self, action: dict):
        t = action.get("type")
        if t == "remove_duplicates":
            self.dedupe.add(action["table"])
        elif t == "keep_duplicates":
            self.dedupe.discard(action["table"])
            self.dismissed.add(f"{action['table']}|remove_duplicates|")
        elif t == "remove_outliers":
            self.drop_extremes.add((action["table"], action["column"]))
        elif t == "date_order":
            self.date_order[(action["table"], action["column"])] = action["value"]
        elif t == "dismiss":
            self.dismissed.add(action["key"])
        elif t == "link":
            if action.get("confirmed", True):
                self.confirmed_links.add(action["id"])
            else:
                self.confirmed_links.discard(action["id"])
                for l in self.links:
                    if l.id == action["id"]:
                        l.confirmed = False
        elif t == "remove_table":
            files = set(self.table_sources.get(action["table"], []))
            self.sources = [s for s in self.sources
                            if (s.file + (f" [{s.sheet}]" if s.sheet else "")) not in files]
        self.rebuild()

    # ---------------------------------------------------------------- reading
    def analysis_tables(self) -> list[str]:
        names = list(self.tables)
        for t in list(self.tables):
            looks = [l for l in self.links if l.left == t and l.confirmed]
            if looks:
                names.insert(0, " + ".join([t] + [l.right for l in looks]))
        return names

    def frame(self, name: str) -> pd.DataFrame:
        """A table, or a linked view like 'Sales + Customers + Stores'."""
        if name in self.tables:
            return self.tables[name]
        parts = name.split(" + ")
        df = self.tables[parts[0]].copy()
        for right in parts[1:]:
            link = next(l for l in self.links if l.left == parts[0] and l.right == right and l.confirmed)
            r = self.tables[right].copy()
            r = r.rename(columns={c: (c if c not in df.columns or c == link.right_col else f"{c} ({right})")
                                  for c in r.columns})
            left_key = df[link.left_col].astype("string").str.strip()
            r_key = r[link.right_col].astype("string").str.strip()
            r = r.drop(columns=[link.right_col]).assign(__k=r_key).drop_duplicates("__k")
            df = df.assign(__k=left_key).merge(r, on="__k", how="left").drop(columns="__k")
        return df

    def view_code(self, name: str) -> str:
        """Python lines that rebuild this table from the exported clean CSVs."""
        if name in self.tables:
            return f"df = pd.read_csv({_csv_name(name)!r})"
        parts = name.split(" + ")
        lines = [f"df = pd.read_csv({_csv_name(parts[0])!r})"]
        for right in parts[1:]:
            link = next(l for l in self.links if l.left == parts[0] and l.right == right and l.confirmed)
            lines.append(f"df = df.merge(pd.read_csv({_csv_name(right)!r}), left_on={link.left_col!r}, "
                         f"right_on={link.right_col!r}, how='left')")
        return "\n".join(lines)

    def profile(self, name: str) -> dict:
        df = self.frame(name)
        cols = []
        for c in df.columns:
            s = df[c]
            role = column_role(s, c)
            ex = s.dropna()
            ex = "" if ex.empty else str(ex.iloc[0])[:40]
            cols.append({"name": c, "role": role, "missing": int(s.isna().sum()),
                         "unique": int(s.nunique(dropna=True)), "example": ex})
        dates = [c["name"] for c in cols if c["role"] == "date"]
        date_range = None
        if dates:
            d = df[dates[0]].dropna()
            if not d.empty:
                date_range = [str(d.min().date()), str(d.max().date())]
        return {"name": name, "rows": int(len(df)), "columns": cols,
                "sources": self.table_sources.get(name, []), "date_range": date_range,
                "missing_share": float(df.isna().mean().mean()) if len(df) else 0.0}

    def preview(self, name: str, n: int = 8) -> dict:
        df = self.frame(name).head(n)
        rows = [[_cell(v) for v in r] for r in df.itertuples(index=False)]
        return {"columns": list(map(str, df.columns)), "rows": rows}

    def state(self) -> dict:
        return {
            "files": len({s.file for s in self.sources}),
            "tables": [self.profile(t) for t in self.tables],
            "links": [l.to_dict() for l in self.links],
            "steps": [dict(s.to_dict(), key=_issue_key(s)) for s in self.steps],
            "errors": self.errors,
            "notes": self.notes,
            "analysis_tables": self.analysis_tables(),
        }

    def export_clean_csv(self, name: str) -> bytes:
        buf = io.StringIO()
        self.tables[name].to_csv(buf, index=False)
        return buf.getvalue().encode("utf-8")


# --------------------------------------------------------------------- helpers
def _csv_name(table: str) -> str:
    return f"clean_{table}.csv"


def _cell(v):
    if v is None or (isinstance(v, float) and pd.isna(v)) or v is pd.NA or v is pd.NaT:
        return ""
    if isinstance(v, pd.Timestamp):
        return str(v.date()) if v == v.normalize() else str(v)
    if isinstance(v, float):
        return f"{v:,.2f}".rstrip("0").rstrip(".")
    if isinstance(v, int):
        return f"{v:,}" if abs(v) >= 10000 else str(v)
    return str(v)[:60]


def _sheet_count(sources, file):
    return sum(1 for s in sources if s.file == file)


def _issue_key(st: Step) -> str:
    return f"{st.table}|{st.action.get('type', '')}|{st.action.get('column', '')}"


def _keyish_pair(a: str, b: str) -> bool:
    ca, cb = canonical(a), canonical(b)
    if not ca or not cb:
        return False
    keyish = lambda c: c.endswith(("id", "code", "key", "no", "number", "msisdn")) or c in ("id", "code")
    if ca == cb:
        return True
    short, long_ = sorted((ca, cb), key=len)
    return len(short) >= 2 and long_.endswith(short) and keyish(short)


def _evaluate_link(a, sa: pd.Series, b, sb: pd.Series, ca, cb) -> Link | None:
    """a is the many side, b must be unique on its key (a lookup)."""
    kb = sb.dropna().astype("string").str.strip()
    if kb.empty or kb.nunique() < len(kb) * 0.999 or kb.nunique() < 2:
        return None
    ka = sa.dropna().astype("string").str.strip()
    if ka.empty:
        return None
    if ka.nunique() == len(ka) and len(ka) < len(kb):
        # one-to-one: only treat as lookup if a is the larger table
        return None
    if (pd.api.types.is_float_dtype(sa) or pd.api.types.is_float_dtype(sb)
            or pd.api.types.is_datetime64_any_dtype(sa) or pd.api.types.is_datetime64_any_dtype(sb)):
        return None  # measurements, not keys
    cov = float(ka.isin(set(kb)).mean())
    if cov < 0.5:
        return None
    unmatched = int(len(sa) - sa.astype("string").str.strip().isin(set(kb)).sum())
    return Link(f"{a}.{ca}->{b}.{cb}", a, ca, b, cb, cov, unmatched)
