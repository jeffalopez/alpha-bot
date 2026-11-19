"""Machine-readable pre-registration front-matter: parse and validate (schema v1).

A pre-registration (`research/prereg/<file>.md`) that the research runner can execute starts with a YAML
front-matter block between two `---` lines. The prose below it (hypothesis, mechanism, criteria) is for
humans; the block is the frozen, executable spec. Schema (every key is checked; unknown keys are refused):

    ---
    schema: 1
    id: r6-1-rerun                       # [a-z0-9][a-z0-9_-]{1,63}; results go to research/results/<id>.md
    kind: trial                          # trial | exploration | rerun (rerun: every row is kind="rerun")
    family: crash_only                   # SPA family tag (default: id); registry rows carry [family:<tag>]
    strategy: alpha_bot.strategies.round6:SpyCrashOnly     # module:Class, module under alpha_bot.strategies
    params: {cash_symbol: CASH}          # overrides of the class's default_params (others stay default)
    free_params: [v_hi, v_target]        # parameters chosen for this idea: at most 3 (CLAUDE.md §6)
    plateau: false                       # true: each free param also at x0.75 and x1.25 (logged trials)
    data: {source: longhist, symbols: [SPY, CASH], extend: true}   # or {source: alpaca_universe, universe_size: 500}
    benchmark: SPY                       # SPY buy-and-hold (INTL windows: each country ETF's buy-and-hold)
    costs: {base_bps: 10, stress_bps: [20], gate_bps: 10}          # every cost >= 5 bps
    speed_limit_basis: excess            # excess (excess-return claim) | absolute (risk-reduction sleeve)
    windows:                             # DEV | PRE_DEV | INTL | DEEPHIST only; nothing may reach 2023-01-01
      - DEV
      - {name: PRE_DEV, start: 1993-01-29, end: 2015-12-31, bps: [10, 5]}
    comparators:                         # optional, re-runs of already-registered specs (kind="rerun")
      - {label: b1, strategy: alpha_bot.strategies.library:SpyVolTarget, params: {cash_symbol: CASH}}
    bars:                                # the verdict: PASS iff every bar holds
      - {window: DEV, metric: psr_excess, op: ">=", value: 0.80}
      - {window: DEV, metric: dsr, op: ">", value: 0.95}
      - {window: DEV, metric: spa_p, op: "<=", value: 0.10}
      - {window: DEV, metric: speed_limit_pass, op: "==", value: 1}
      - {window: PRE_DEV, metric: sharpe, op: ">=", ref: b1.sharpe, plus: -0.05}
      - {window: INTL, metric: sharpe, op: ">", ref: bench.sharpe, min_count: 5}
    ---

Window defaults: DEV 2016-01-01 → 2022-12-31 (`research.run_dev`), PRE_DEV 1993-01-29 → 2015-12-31, INTL
2000-01-01 → 2022-12-31 on the 7 country ETFs (`longhist.COUNTRY_ETFS`), DEEPHIST 1970-01-31 → 1992-12-31
(Ken French daily market, monthly returns). Bars: `metric` (see `METRICS`) of the main strategy in
`window` at `bps` (default: the window's first cost) compared by `op` with a number (`value`) or another
run's metric (`ref`: `bench.<metric>` or `<comparator label>.<metric>`), transformed as `ref × times + plus`.
INTL bars count the countries that satisfy the bar and need `min_count` of them (default: all).
"""
from __future__ import annotations

import hashlib
import re
from dataclasses import dataclass, field
from datetime import date, datetime
from pathlib import Path
from typing import Any

import pandas as pd
import yaml

SCHEMA_VERSION = 1
HOLDOUT_START = pd.Timestamp("2023-01-01")
MAX_FREE_PARAMS = 3
MIN_BPS = 5.0
KINDS = ("trial", "exploration", "rerun")
SOURCES = ("longhist", "alpaca_universe")
SPEED_BASES = ("excess", "absolute")
OPS = (">=", ">", "<=", "<", "==")
# Default window bounds. Every window ends before the holdout; there is no HOLDOUT window, by design.
WINDOWS: dict[str, tuple[str, str]] = {
    "DEV": ("2016-01-01", "2022-12-31"),
    "PRE_DEV": ("1993-01-29", "2015-12-31"),
    "INTL": ("2000-01-01", "2022-12-31"),
    "DEEPHIST": ("1970-01-31", "1992-12-31"),
}
WINDOW_LIMITS: dict[str, tuple[str, str]] = {      # a window's custom start/end must stay inside these
    "DEV": ("2016-01-01", "2022-12-31"),
    "PRE_DEV": ("1980-01-01", "2015-12-31"),
    "INTL": ("1996-01-01", "2022-12-31"),
    "DEEPHIST": ("1927-01-01", "2022-12-31"),
}
# Per-run metrics a bar may use (`bench.<m>` for the benchmark's, where it exists).
METRICS = ("sharpe", "sharpe_tbill", "cagr", "vol", "max_drawdown", "abs_max_drawdown", "turnover", "psr_excess",
           "sharpe_vs_bench", "dsr", "speed_limit_pass", "speed_limit_cost", "n_obs")
WINDOW_METRICS = ("spa_p", "spa_p_volmatched")   # computed once per window over the family
BENCH_METRICS = ("sharpe", "sharpe_tbill", "cagr", "vol", "max_drawdown", "abs_max_drawdown")
# Metrics the runner never computes in a window (runner.gates / runner._deep): a bar on one could never pass.
# INTL has one series per country and DEEPHIST is monthly, so no family SPA; DEEPHIST also has no daily excess
# series vs SPY (no PSR / DSR) and no speed limit.
NOT_COMPUTED: dict[str, frozenset[str]] = {
    "INTL": frozenset(WINDOW_METRICS),
    "DEEPHIST": frozenset(WINDOW_METRICS) | {"psr_excess", "dsr", "speed_limit_pass", "speed_limit_cost"},
}
TOP_KEYS = {"schema", "id", "kind", "family", "strategy", "params", "free_params", "plateau", "data", "benchmark",
            "costs", "speed_limit_basis", "windows", "comparators", "bars", "rerun_of", "notes"}
REQUIRED = ("schema", "id", "kind", "strategy", "params", "free_params", "data", "benchmark", "costs", "windows",
            "bars")
ID_RE = re.compile(r"^[a-z0-9][a-z0-9_-]{1,63}$")
LABEL_RE = re.compile(r"^[a-z][a-z0-9_]{0,31}$")
STRATEGY_RE = re.compile(r"^alpha_bot\.strategies\.[a-z0-9_]+(\.[a-z0-9_]+)*:[A-Za-z_][A-Za-z0-9_]*$")
DATE_RE = re.compile(r"(\d{4})-(\d{2})-(\d{2})")
FRONT_RE = re.compile(r"\A---[ \t]*\r?\n(.*?)\r?\n---[ \t]*(\r?\n|\Z)", re.S)


class PreregError(ValueError):
    """The pre-registration front-matter is missing or breaks the schema."""


@dataclass(frozen=True)
class Window:
    name: str
    start: pd.Timestamp
    end: pd.Timestamp
    bps: tuple[float, ...]
    countries: tuple[str, ...] = ()

    @property
    def key(self) -> str:
        return self.name


@dataclass(frozen=True)
class Comparator:
    label: str
    strategy: str
    params: dict


@dataclass(frozen=True)
class Bar:
    window: str
    metric: str
    op: str
    value: float | None = None
    ref: str | None = None
    plus: float = 0.0
    times: float = 1.0
    bps: float | None = None
    min_count: int | None = None

    def describe(self) -> str:
        rhs = f"{self.value:g}" if self.ref is None else (
            self.ref + (f" × {self.times:g}" if self.times != 1 else "") + (f" {self.plus:+g}" if self.plus else ""))
        cnt = f" in ≥ {self.min_count} countries" if self.min_count else ""
        at = f" @{self.bps:g} bps" if self.bps is not None else ""
        return f"{self.window}{at}: {self.metric} {self.op} {rhs}{cnt}"


@dataclass(frozen=True)
class Prereg:
    path: Path
    sha256: str
    raw: dict
    id: str
    kind: str
    family: str
    strategy: str
    params: dict
    free_params: tuple[str, ...]
    plateau: bool
    data: dict
    benchmark: str
    base_bps: float
    stress_bps: tuple[float, ...]
    gate_bps: float
    speed_limit_basis: str
    windows: tuple[Window, ...]
    comparators: tuple[Comparator, ...]
    bars: tuple[Bar, ...]
    rerun_of: str | None = None
    notes: str = ""
    errors: list[str] = field(default_factory=list)

    def window(self, name: str) -> Window:
        return next(w for w in self.windows if w.name == name)


def file_sha256(path: Path | str) -> str:
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def split_front_matter(text: str) -> tuple[dict, str]:
    m = FRONT_RE.match(text)
    if not m:
        raise PreregError("no front-matter: the file must start with a '---' line, the YAML block, and a '---' line "
                          "(see research/prereg/TEMPLATE.md)")
    try:
        doc = yaml.safe_load(m.group(1))
    except yaml.YAMLError as e:
        raise PreregError(f"front-matter is not valid YAML: {e}") from e
    if not isinstance(doc, dict):
        raise PreregError("front-matter must be a YAML mapping")
    return doc, text[m.end():]


def _ts(v: Any, what: str) -> pd.Timestamp:
    if isinstance(v, datetime | date):
        return pd.Timestamp(v)
    if isinstance(v, str) and DATE_RE.fullmatch(v.strip()):
        return pd.Timestamp(v.strip())
    raise PreregError(f"{what}: expected a YYYY-MM-DD date, got {v!r}")


def _scan_holdout_dates(obj: Any, where: str, errors: list[str]) -> None:
    """Any date anywhere in the front-matter on or after 2023-01-01 is refused (holdout lock)."""
    if isinstance(obj, dict):
        for k, v in obj.items():
            _scan_holdout_dates(v, f"{where}.{k}", errors)
    elif isinstance(obj, list | tuple):
        for i, v in enumerate(obj):
            _scan_holdout_dates(v, f"{where}[{i}]", errors)
    elif isinstance(obj, datetime | date):
        if pd.Timestamp(obj) >= HOLDOUT_START:
            errors.append(f"{where}: date {obj} is inside the locked holdout (≥ 2023-01-01)")
    elif isinstance(obj, str):
        for y, mo, d in DATE_RE.findall(obj):
            try:
                if pd.Timestamp(f"{y}-{mo}-{d}") >= HOLDOUT_START:
                    errors.append(f"{where}: date {y}-{mo}-{d} is inside the locked holdout (≥ 2023-01-01)")
            except ValueError:
                continue


def _num(v: Any, what: str, errors: list[str], minimum: float | None = None) -> float | None:
    if isinstance(v, bool) or not isinstance(v, int | float):
        errors.append(f"{what}: expected a number, got {v!r}")
        return None
    if minimum is not None and v < minimum:
        errors.append(f"{what}: {v} < {minimum:g} (CLAUDE.md §6: costs always ≥ 5 bps)")
    return float(v)


def _windows(raw: Any, base_bps: float | None, stress: tuple[float, ...], errors: list[str]) -> list[Window]:
    if not isinstance(raw, list) or not raw:
        errors.append("windows: a non-empty list")
        return []
    out: list[Window] = []
    for i, w in enumerate(raw):
        spec = {"name": w} if isinstance(w, str) else w
        if not isinstance(spec, dict) or "name" not in spec:
            errors.append(f"windows[{i}]: a window name or a mapping with 'name'")
            continue
        unknown = set(spec) - {"name", "start", "end", "bps", "countries"}
        if unknown:
            errors.append(f"windows[{i}]: unknown keys {sorted(unknown)}")
        name = str(spec["name"]).upper()
        if name not in WINDOWS:
            errors.append(f"windows[{i}]: {spec['name']!r} is not allowed; only {list(WINDOWS)} (the holdout is "
                          "evaluated only by backtest/holdout.py, never by the runner)")
            continue
        if any(x.name == name for x in out):
            errors.append(f"windows[{i}]: {name} listed twice")
            continue
        try:
            start = _ts(spec.get("start", WINDOWS[name][0]), f"windows[{i}].start")
            end = _ts(spec.get("end", WINDOWS[name][1]), f"windows[{i}].end")
        except PreregError as e:
            errors.append(str(e))
            continue
        lo, hi = (pd.Timestamp(x) for x in WINDOW_LIMITS[name])
        if end >= HOLDOUT_START or start >= HOLDOUT_START:
            errors.append(f"windows[{i}] {name}: {start.date()} → {end.date()} touches the locked holdout "
                          "(≥ 2023-01-01)")
        elif start < lo or end > hi or start >= end:
            errors.append(f"windows[{i}] {name}: {start.date()} → {end.date()} must lie inside {lo.date()} → "
                          f"{hi.date()} with start < end")
        bps = spec.get("bps")
        if bps is None:
            bl = ((base_bps,) if base_bps is not None else ()) + (stress if name in ("DEV", "PRE_DEV") else ())
        else:
            bl = tuple(x for x in (_num(b, f"windows[{i}].bps", errors, MIN_BPS)
                                   for b in (bps if isinstance(bps, list) else [bps])) if x is not None)
        if len(set(bl)) != len(bl):
            errors.append(f"windows[{i}].bps: duplicate costs")
        countries = spec.get("countries")
        if countries is not None and name != "INTL":
            errors.append(f"windows[{i}]: 'countries' only applies to INTL")
        if name == "INTL":
            from alpha_bot.data.longhist import COUNTRY_ETFS, COUNTRY_SPARES
            countries = list(countries) if countries is not None else list(COUNTRY_ETFS)
            bad = [c for c in countries if c not in COUNTRY_ETFS and c not in COUNTRY_SPARES]
            if bad or not countries:
                errors.append(f"windows[{i}].countries: unknown {bad}")
        out.append(Window(name, start, end, tuple(bl), tuple(countries or ())))
    return out


def _bar(i: int, b: Any, window_names: set[str], labels: set[str], errors: list[str]) -> Bar | None:
    if not isinstance(b, dict):
        errors.append(f"bars[{i}]: a mapping")
        return None
    unknown = set(b) - {"window", "metric", "op", "value", "ref", "plus", "times", "bps", "min_count"}
    if unknown:
        errors.append(f"bars[{i}]: unknown keys {sorted(unknown)}")
    w = str(b.get("window", "")).upper()
    if w not in window_names:
        errors.append(f"bars[{i}]: window {b.get('window')!r} not in this prereg: {sorted(window_names)}")
    m = b.get("metric")
    if m not in METRICS and m not in WINDOW_METRICS:
        errors.append(f"bars[{i}]: metric {m!r} unknown; one of {list(METRICS + WINDOW_METRICS)}")
    op = b.get("op")
    if op not in OPS:
        errors.append(f"bars[{i}]: op {op!r} not in {list(OPS)}")
    has_v, has_r = "value" in b, "ref" in b
    if has_v == has_r:
        errors.append(f"bars[{i}]: give exactly one of 'value' or 'ref'")
    value = _num(b["value"], f"bars[{i}].value", errors) if has_v else None
    ref = None
    if has_r:
        ref = str(b["ref"])
        who, _, rm = ref.partition(".")
        if who != "bench" and who not in labels:
            errors.append(f"bars[{i}].ref: {ref!r} must be bench.<metric> or <comparator label>.<metric>")
        if (who == "bench" and rm not in BENCH_METRICS) or (who != "bench" and rm not in METRICS):
            errors.append(f"bars[{i}].ref: unknown metric {rm!r}")
        if m in WINDOW_METRICS:
            errors.append(f"bars[{i}]: window metric {m} takes a 'value', not a 'ref'")
    plus = _num(b.get("plus", 0.0), f"bars[{i}].plus", errors) or 0.0
    times = _num(b.get("times", 1.0), f"bars[{i}].times", errors)
    bps = _num(b["bps"], f"bars[{i}].bps", errors, MIN_BPS) if "bps" in b else None
    mc = b.get("min_count")
    if mc is not None and (w != "INTL" or not isinstance(mc, int) or isinstance(mc, bool) or mc < 1):
        errors.append(f"bars[{i}].min_count: a positive integer, INTL windows only")
    return Bar(w, str(m), str(op), value, ref, plus, 1.0 if times is None else times, bps, mc)


def parse(path: Path | str, *, strict: bool = True) -> Prereg:
    """Parse and validate. strict=True raises `PreregError` listing every problem."""
    path = Path(path)
    if not path.exists():
        raise PreregError(f"{path}: no such pre-registration")
    text = path.read_text()
    raw, _body = split_front_matter(text)
    errors: list[str] = []
    unknown = set(raw) - TOP_KEYS
    if unknown:
        errors.append(f"unknown keys {sorted(unknown)} (schema v{SCHEMA_VERSION}: {sorted(TOP_KEYS)})")
    for k in REQUIRED:
        if k not in raw:
            errors.append(f"missing required key '{k}'")
    if raw.get("schema") != SCHEMA_VERSION:
        errors.append(f"schema: must be {SCHEMA_VERSION}")
    for k in ("params", "data", "windows", "comparators", "bars"):   # the spec, not the prose (notes, rerun_of)
        _scan_holdout_dates(raw.get(k), k, errors)
    pid = str(raw.get("id", ""))
    if not ID_RE.match(pid):
        errors.append(f"id: {pid!r} must match {ID_RE.pattern}")
    kind = raw.get("kind")
    if kind not in KINDS:
        errors.append(f"kind: {kind!r} not in {list(KINDS)}")
    strategy = str(raw.get("strategy", ""))
    if not STRATEGY_RE.match(strategy):
        errors.append(f"strategy: {strategy!r} must be 'alpha_bot.strategies.<module>:<Class>'")
    params = raw.get("params", {})
    if params is None:
        params = {}
    if not isinstance(params, dict):
        errors.append("params: a mapping")
        params = {}
    free = raw.get("free_params", [])
    if not isinstance(free, list) or not all(isinstance(x, str) for x in free):
        errors.append("free_params: a list of parameter names")
        free = []
    if len(free) > MAX_FREE_PARAMS:
        errors.append(f"free_params: {len(free)} > {MAX_FREE_PARAMS} free parameters (CLAUDE.md §6 / TEMPLATE §4)")
    if len(set(free)) != len(free):
        errors.append("free_params: duplicates")
    plateau = raw.get("plateau", False)
    if not isinstance(plateau, bool):
        errors.append("plateau: true | false")
    if plateau and not free:
        errors.append("plateau: true needs free_params")
    data = raw.get("data", {})
    if not isinstance(data, dict) or data.get("source") not in SOURCES:
        errors.append(f"data.source: one of {list(SOURCES)}")
        data = data if isinstance(data, dict) else {}
    if data.get("source") == "longhist":
        syms = data.get("symbols")
        if not isinstance(syms, list) or not syms or not all(isinstance(s, str) for s in syms):
            errors.append("data.symbols: a non-empty list of tickers (longhist)")
        if not isinstance(data.get("extend", False), bool):
            errors.append("data.extend: true | false")
        if set(data) - {"source", "symbols", "extend"}:
            errors.append(f"data: unknown keys {sorted(set(data) - {'source', 'symbols', 'extend'})}")
    elif data.get("source") == "alpaca_universe":
        if not isinstance(data.get("universe_size", 500), int):
            errors.append("data.universe_size: an integer")
        if data.get("universe_tag", "") not in ("", "v2", "v2_2000"):
            errors.append("data.universe_tag: '' (v1 build), v2 or v2_2000 (EDGAR survivorship builds)")
        if data.get("delisting") not in (None, "edgar"):
            errors.append("data.delisting: edgar (EDGAR end-reason haircut) or omitted")
        keys = {"source", "universe_size", "universe_tag", "delisting"}
        if set(data) - keys:
            errors.append(f"data: unknown keys {sorted(set(data) - keys)}")
    if raw.get("benchmark") != "SPY":
        errors.append("benchmark: only SPY (buy-and-hold) is supported (CLAUDE.md §4)")
    costs = raw.get("costs", {})
    if not isinstance(costs, dict) or "base_bps" not in costs:
        errors.append("costs: a mapping with base_bps (and optional stress_bps, gate_bps)")
        costs = costs if isinstance(costs, dict) else {}
    if set(costs) - {"base_bps", "stress_bps", "gate_bps"}:
        errors.append(f"costs: unknown keys {sorted(set(costs) - {'base_bps', 'stress_bps', 'gate_bps'})}")
    base = _num(costs.get("base_bps", 5.0), "costs.base_bps", errors, MIN_BPS)
    stress_raw = costs.get("stress_bps", [])
    stress = tuple(x for x in (_num(s, "costs.stress_bps", errors, MIN_BPS)
                               for s in (stress_raw if isinstance(stress_raw, list) else [stress_raw]))
                   if x is not None)
    gate = _num(costs.get("gate_bps", 10.0), "costs.gate_bps", errors, MIN_BPS)
    basis = raw.get("speed_limit_basis", "excess")
    if basis not in SPEED_BASES:
        errors.append(f"speed_limit_basis: one of {list(SPEED_BASES)}")
    windows = _windows(raw.get("windows"), base, stress, errors)
    names = {w.name for w in windows}
    if data.get("source") == "alpaca_universe" and names - {"DEV"}:
        errors.append("data.source alpaca_universe: Alpaca history starts 2016, so only the DEV window is allowed")
    if names & {"INTL", "DEEPHIST"} and set(data.get("symbols") or []) - {"SPY", "CASH"}:
        errors.append("INTL / DEEPHIST windows need a SPY + CASH sleeve (data.symbols ⊆ [SPY, CASH])")
    comps: list[Comparator] = []
    for i, c in enumerate(raw.get("comparators") or []):
        if not isinstance(c, dict) or set(c) - {"label", "strategy", "params"} or "label" not in c \
                or "strategy" not in c:
            errors.append(f"comparators[{i}]: a mapping with label, strategy and optional params")
            continue
        if not LABEL_RE.match(str(c["label"])) or c["label"] in ("bench", "main"):
            errors.append(f"comparators[{i}].label: {c['label']!r} must match {LABEL_RE.pattern}, not bench/main")
        if not STRATEGY_RE.match(str(c["strategy"])):
            errors.append(f"comparators[{i}].strategy: must be 'alpha_bot.strategies.<module>:<Class>'")
        if any(x.label == c["label"] for x in comps):
            errors.append(f"comparators[{i}].label: duplicate {c['label']!r}")
        comps.append(Comparator(str(c["label"]), str(c["strategy"]), dict(c.get("params") or {})))
    labels = {c.label for c in comps}
    bars_raw = raw.get("bars")
    bars: list[Bar] = []
    if not isinstance(bars_raw, list) or not bars_raw:
        errors.append("bars: a non-empty list (the verdict is decided by them, now)")
    else:
        bars = [b for b in (_bar(i, b, names, labels, errors) for i, b in enumerate(bars_raw)) if b is not None]
    for i, b in enumerate(bars):
        if b.bps is not None and b.window in names and b.bps not in windows[[w.name for w in windows].index(
                b.window)].bps:
            errors.append(f"bars[{i}].bps: {b.bps:g} is not a cost run in window {b.window}")
    for i, b in enumerate(bars):
        never = NOT_COMPUTED.get(b.window, frozenset())
        ref_metric = b.ref.partition(".")[2] if b.ref else None
        for m in sorted({b.metric, ref_metric} & never):
            errors.append(f"bars[{i}]: the runner does not compute {m} in {b.window} windows (no family SPA on "
                          "INTL/DEEPHIST; no PSR, DSR or speed limit on DEEPHIST), so this bar could never pass: "
                          "put it on a DEV or PRE_DEV window, or drop it and say why in §7")
    if kind == "trial":   # CLAUDE.md §6 required gates for new candidates
        if not any(b.metric == "spa_p" for b in bars):
            errors.append("kind trial: bars must include the Hansen SPA gate (metric spa_p, CLAUDE.md §6)")
        if not any(b.metric == "speed_limit_pass" for b in bars):
            errors.append("kind trial: bars must include Carver's speed limit (metric speed_limit_pass, §6)")
    if kind == "rerun" and not raw.get("rerun_of"):
        errors.append("kind rerun: rerun_of must name the original pre-registration it reproduces")
    family = str(raw.get("family") or pid)
    if not ID_RE.match(family):
        errors.append(f"family: {family!r} must match {ID_RE.pattern}")
    if errors and strict:
        raise PreregError(f"{path}: {len(errors)} problem(s):\n  - " + "\n  - ".join(errors))
    return Prereg(path=path, sha256=file_sha256(path), raw=raw, id=pid, kind=str(kind), family=family,
                  strategy=strategy, params=dict(params), free_params=tuple(free), plateau=bool(plateau),
                  data=dict(data), benchmark=str(raw.get("benchmark")), base_bps=base or MIN_BPS,
                  stress_bps=stress, gate_bps=gate or 10.0, speed_limit_basis=str(basis), windows=tuple(windows),
                  comparators=tuple(comps), bars=tuple(bars), rerun_of=raw.get("rerun_of"),
                  notes=str(raw.get("notes") or ""), errors=errors)


def validate(path: Path | str) -> list[str]:
    """Every schema problem (empty list = valid)."""
    try:
        return parse(path, strict=False).errors
    except PreregError as e:
        return [str(e)]
