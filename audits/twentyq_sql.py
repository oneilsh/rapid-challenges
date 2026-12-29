"""Twenty Questions feasibility audit: packed lookups and the aggregate queries.

The Workbench refuses copies of CDR rows into tables and BigQuery sessions, so every
lookup travels with its query as ONE packed INT64 array parameter, unpacked in a
subquery (`unpack_sql`). Two arrays are never joined on their offsets (aou-on-mondo
run 4: 9 slot-hours on a 1% trial). Query text uses `{t:name}` (a CDR table or a
lookup), `{p:name}` (a scalar parameter), `{sample}` and `{bg_sample}` (person filters),
filled by a runner: `bigquery_runner` here, a DuckDB one in the tests, which run the
same text on fixture tables. The SQL keeps to what both engines accept (`CAST(.. AS
DATE)`, `SUM(CASE ..)` not `COUNTIF`, anti-joins as `LEFT JOIN .. IS NULL`, `DIV`/`MOD`
only in the BigQuery unpacking).

Packing and the label resolution follow aou-on-mondo (commit 0be9016):
`aou_mondo/vocab.py` `pack_links` / `BigQueryUsage.LINKS_SQL` and
`aou_mondo/counting.py` `COUNT_SQL` (a source-keyed link wins; standard-keyed links apply
only when the record's source concept is not a step-1 key).

Every query returns aggregated rows keyed by disease index, rule and metric: no person
ids leave BigQuery.
"""
from __future__ import annotations

import datetime as dt
import json
import re
from typing import Callable

import numpy as np
import pandas as pd

from rapidaudit.aou import guarded_query

# ---- field specs: (name, bits), low bits last ----------------------------------------

Spec = tuple[tuple[str, int], ...]
LINKS: Spec = (("concept_id", 34), ("label", 24), ("step", 2))   # step field = step - 1
LD: Spec = (("label", 24), ("d_idx", 16))
ANC: Spec = (("label", 24), ("d_idx", 16), ("dist", 8))
YT: Spec = (("concept_id", 34), ("y_idx", 16))
DX: Spec = (("d_idx", 16), ("x_idx", 16))
XY: Spec = (("x_idx", 16), ("y_idx", 16))
HPOC: Spec = (("concept_id", 34),)

# `run(template, lookups, params, label)`: lookups maps a `{t:name}` placeholder to
# (frame, spec); params maps a `{p:name}` placeholder to (BigQuery type, value).
Runner = Callable[[str, dict[str, tuple[pd.DataFrame, tuple]], dict[str, tuple[str, object]],
                   str], pd.DataFrame]

CDR_TABLES = frozenset({"condition_occurrence", "drug_exposure", "measurement",
                        "procedure_occurrence", "visit_occurrence", "concept",
                        "concept_ancestor"})


def _bits(spec: Spec) -> int:
    total = sum(b for _, b in spec)
    if total > 63:
        raise ValueError(f"spec needs {total} bits; an INT64 holds 63 non-negative")
    return total


def pack(df: pd.DataFrame, spec: Spec) -> list[int]:
    """One non-negative INT64 per row of `df`, fields in `spec` order (the last field in
    the lowest bits). Raises ValueError naming the field for a missing, non-integer,
    negative or too-large value."""
    _bits(spec)
    out = np.zeros(len(df), dtype=np.int64)
    for name, bits in spec:
        col = df[name]
        if col.isna().any():
            raise ValueError(f"{name}: missing value(s)")
        vals = [int(v) for v in col]
        if any(v != x for v, x in zip(vals, col)):
            raise ValueError(f"{name}: non-integer value(s)")
        if vals and (min(vals) < 0 or max(vals) >= 1 << bits):
            bad = next(v for v in vals if not 0 <= v < 1 << bits)
            raise ValueError(f"{name}: {bad} does not fit in {bits} bits "
                             f"(0 <= value < {1 << bits})")
        out = out * (1 << bits) + np.asarray(vals, dtype=np.int64)
    return [int(v) for v in out]


def unpack(ints, spec: Spec) -> pd.DataFrame:
    """Python mirror of `unpack_sql`: int64 columns named by `spec`."""
    a = np.asarray(list(ints), dtype=np.int64)
    shift = _bits(spec)
    cols = {}
    for name, bits in spec:
        shift -= bits
        cols[name] = (a >> shift) & ((1 << bits) - 1)
    return pd.DataFrame(cols, columns=[n for n, _ in spec]).astype("int64")


def unpack_sql(param: str, spec: Spec) -> str:
    """BigQuery subquery unpacking the INT64 array `@param` into `spec`'s columns."""
    low = _bits(spec)
    parts = []
    for i, (name, bits) in enumerate(spec):
        low -= bits
        e = "k" if low == 0 else f"DIV(k, {1 << low})"
        if i > 0:
            e = f"MOD({e}, {1 << bits})"
        parts.append(f"{e} AS {name}")
    return f"(SELECT {', '.join(parts)} FROM UNNEST(@{param}) AS k)"


# ---- lookups -------------------------------------------------------------------------

def mondo_int(mondo_id: str) -> int:
    """`MONDO:0012345` -> 12345."""
    pre, _, num = str(mondo_id).partition(":")
    if pre != "MONDO" or not num.isdigit():
        raise ValueError(f"not a Mondo id: {mondo_id!r}")
    return int(num)


def _labels(mondo_ids) -> list[int]:
    return [mondo_int(m) for m in mondo_ids]


def query_lookups(links: pd.DataFrame, label_targets: pd.DataFrame,
                  anc_targets: pd.DataFrame, yt: pd.DataFrame, dx: pd.DataFrame,
                  xy: pd.DataFrame) -> dict[str, tuple[pd.DataFrame, Spec]]:
    """The four queries' lookups, keyed by placeholder name: `links` and `links_head`
    (ladder_links), `ld` (label_targets), `anc` (ancestor_targets), `yt` (y_tags: the
    directly mapped concepts, expanded in the query), `dx` and `xy` (dx_xy).

    Trimmed without changing any result, to keep each request under BigQuery's 10 MB
    limit: `links` holds standard-keyed links (steps 2, 4) only for labels in `ld`
    (YIELD, SIGNAL, BG), `links_head` also those for labels in `anc` (HEAD); both keep
    every step-1 link (a source key blocks its record's standard links whatever its
    label). `yt` only for `y_idx` in `xy`. Every lookup is packed once here, so a value
    that does not fit its field raises ValueError before any query runs."""
    bad = sorted(set(links["step"]) - {1, 2, 4})
    if bad:
        raise ValueError(f"step: links must be steps 1, 2 or 4, got {bad}")
    lab = pd.DataFrame({"concept_id": links["concept_id"].astype("int64").values,
                        "label": _labels(links["mondo_id"]),
                        "step": links["step"].astype("int64").values - 1})
    ld = pd.DataFrame({"label": _labels(label_targets["mondo_id"]),
                       "d_idx": label_targets["d_idx"].astype("int64").values})
    anc = pd.DataFrame({"label": _labels(anc_targets["mondo_id"]),
                        "d_idx": anc_targets["d_idx"].astype("int64").values,
                        "dist": anc_targets["dist"].astype("int64").values})
    lab = lab.drop_duplicates().sort_values(["concept_id", "label", "step"])

    def trim(labels):
        return lab[(lab["step"] == 0) | lab["label"].isin(labels)].reset_index(drop=True)

    yt = yt[yt["y_idx"].isin(set(xy["y_idx"]))][["concept_id", "y_idx"]].drop_duplicates()
    out = {"links": (trim(set(ld["label"])), LINKS),
           "links_head": (trim(set(ld["label"]) | set(anc["label"])), LINKS),
           "ld": (ld.drop_duplicates().reset_index(drop=True), LD),
           "anc": (anc.drop_duplicates().reset_index(drop=True), ANC),
           "yt": (yt.reset_index(drop=True), YT),
           "dx": (dx[["d_idx", "x_idx"]].drop_duplicates().reset_index(drop=True), DX),
           "xy": (xy[["x_idx", "y_idx"]].drop_duplicates().reset_index(drop=True), XY)}
    for frame, spec in out.values():
        pack(frame, spec)
    return out


def hpoc_lookup(concept_ids) -> dict[str, tuple[pd.DataFrame, Spec]]:
    """`HPO_DESC_SQL`'s lookup: the distinct OMOP concepts the HPO SSSOM maps to."""
    ids = sorted({int(c) for c in concept_ids})
    frame = pd.DataFrame({"concept_id": pd.Series(ids, dtype="int64")})
    pack(frame, HPOC)
    return {"hpoc": (frame, HPOC)}


# ---- text ----------------------------------------------------------------------------

_PH = re.compile(r"\{(t|p):([a-z_][a-z0-9_]*)\}")


def sample_clause(pct: int | None, col: str = "person_id") -> str:
    """A filter keeping about `pct`% of persons (hash of the person id); "" for none."""
    if not pct:
        return ""
    pct = int(pct)
    if not 0 < pct <= 100:
        raise ValueError(f"sample percent must be 1..100, got {pct}")
    if pct == 100:
        return ""
    return f"AND MOD(ABS(FARM_FINGERPRINT(CAST({col} AS STRING))), 100) < {pct}"


def fill(sql: str, tables: dict[str, str], params: dict[str, str], sample: str = "",
         bg_sample: str = "") -> str:
    """Replace `{t:name}` with `tables[name]`, `{p:name}` with `params[name]`, `{sample}`
    and `{bg_sample}` with the given filters. A missing name raises KeyError."""
    def sub(m):
        src = tables if m.group(1) == "t" else params
        if m.group(2) not in src:
            raise KeyError(f"no value for {{{m.group(1)}:{m.group(2)}}}")
        return src[m.group(2)]
    out = _PH.sub(sub, sql).replace("{sample}", sample).replace("{bg_sample}", bg_sample)
    left = re.search(r"\{[a-z0-9_:]+\}", out)
    if left:
        raise KeyError(f"unfilled placeholder {left.group(0)}")
    return out


def bigquery_job(template: str, lookups: dict, params: dict, *, cdr: str,
                 sample_pct: int | None = None,
                 bg_sample_pct: int | None = None) -> tuple[str, dict]:
    """(query text, query params) for BigQuery: each lookup the template names becomes an
    INT64 array param named after its placeholder and is unpacked by `unpack_sql`; CDR
    tables become `` `cdr.name` ``; `{p:name}` becomes `@name`."""
    found = _PH.findall(template)
    tables, qp = {}, {}
    for name in sorted({n for k, n in found if k == "t"}):
        if name in lookups:
            frame, spec = lookups[name]
            tables[name] = unpack_sql(name, spec)
            qp[name] = ("INT64", pack(frame, spec))
        elif name in CDR_TABLES:
            tables[name] = f"`{cdr}.{name}`"
        else:
            raise KeyError(f"{{t:{name}}} is neither a lookup nor a known CDR table")
    pnames = sorted({n for k, n in found if k == "p"})
    for name in pnames:
        if name not in params:
            raise KeyError(f"no value for {{p:{name}}}")
        qp[name] = params[name]
    text = fill(template, tables, {n: f"@{n}" for n in pnames},
                sample=sample_clause(sample_pct), bg_sample=sample_clause(bg_sample_pct))
    return text, qp


def _scalar_json(v) -> str:
    """A parameter value as google-cloud-bigquery sends it (INT64 and DATE as strings)."""
    if isinstance(v, (dt.date, dt.datetime)):
        return v.isoformat()
    if isinstance(v, (int, np.integer)):
        return str(int(v))
    return str(v)


def param_api_repr(name: str, typ: str, value) -> dict:
    """The JSON resource google-cloud-bigquery's `ArrayQueryParameter` /
    `ScalarQueryParameter.to_api_repr()` builds: every INT64 array element is its own
    `{"value": "<digits>"}` object, about 30 bytes, which is why the lookups are sized."""
    if isinstance(value, (list, tuple)):
        return {"parameterType": {"type": "ARRAY", "arrayType": {"type": typ}},
                "parameterValue": {"arrayValues": [{"value": _scalar_json(v)}
                                                   for v in value]},
                "name": name}
    return {"parameterType": {"type": typ}, "parameterValue": {"value": _scalar_json(value)},
            "name": name}


def request_bytes(text: str, qp: dict) -> dict[str, int]:
    """Bytes of a job's request as the client serialises it (`json.dumps`, ASCII): the
    query text, each parameter, and `total`. The JSON envelope around them adds well under
    a kilobyte."""
    out = {"query": len(json.dumps(text))}
    for name, (typ, value) in qp.items():
        out[name] = len(json.dumps(param_api_repr(name, typ, value)))
    out["total"] = sum(out.values())
    return out


def _check_request(label: str, sizes: dict[str, int], max_mb: float) -> None:
    if sizes["total"] > max_mb * 1e6:
        parts = {k: v for k, v in sizes.items() if k not in ("total", "query")}
        big = max(parts, key=parts.get) if parts else "query"
        raise RuntimeError(
            f"{label}: request is {sizes['total'] / 1e6:.2f} MB, over the "
            f"{max_mb:g} MB limit (BigQuery refuses requests over 10 MB; largest lookup "
            f"{big}: {sizes.get(big, 0) / 1e6:.2f} MB). Raise --max-request-mb only if "
            f"BigQuery accepts it.")


def bigquery_runner(client, cdr: str, *, sample_pct: int | None, bg_sample_pct: int | None,
                    max_gb: float, timeout_min: float, stats: dict,
                    max_request_mb: float | None = None) -> Runner:
    """A `Runner` on BigQuery: `bigquery_job`, a request-size check (refused above
    `max_request_mb`, before BigQuery sees it), then `guarded_query` (dry run, byte cap,
    timeout; GB billed and slot-hours added into `stats`)."""
    def run(template, lookups, params, label):
        text, qp = bigquery_job(template, lookups, params, cdr=cdr, sample_pct=sample_pct,
                                bg_sample_pct=bg_sample_pct)
        if max_request_mb is not None:
            _check_request(label, request_bytes(text, qp), max_request_mb)
        return guarded_query(client, text, qp, max_gb=max_gb, timeout_min=timeout_min,
                             label=label, stats=stats)
    return run


# ---- SQL -----------------------------------------------------------------------------

# Vocabulary only (no persons): standard Condition-domain OMOP descendants of the
# HPO-mapped concepts, self rows included even where concept_ancestor lacks them.
HPO_DESC_SQL = """
SELECT CAST(concept_id AS INT64) AS concept_id, CAST(descendant_id AS INT64) AS descendant_id
FROM (
  SELECT h.concept_id, ca.descendant_concept_id AS descendant_id
  FROM {t:hpoc} h
  JOIN {t:concept_ancestor} ca ON ca.ancestor_concept_id = h.concept_id
  JOIN {t:concept} c ON c.concept_id = ca.descendant_concept_id
  WHERE c.standard_concept = 'S' AND c.domain_id = 'Condition'
  UNION ALL
  SELECT h.concept_id, h.concept_id AS descendant_id
  FROM {t:hpoc} h
  JOIN {t:concept} c ON c.concept_id = h.concept_id
  WHERE c.standard_concept = 'S' AND c.domain_id = 'Condition') u
GROUP BY concept_id, descendant_id
"""

_COND = """cond AS (
  SELECT person_id, condition_source_concept_id AS src, condition_concept_id AS std,
         CAST(condition_start_date AS DATE) AS d
  FROM {t:condition_occurrence}
  WHERE condition_start_date IS NOT NULL {sample})"""

# Per condition record its Mondo labels: a step-1 link on the source concept wins;
# otherwise the standard concept's step-2 / step-4 links (the two are disjoint), and
# only when the source concept is not a step-1 key (aou-on-mondo counting.COUNT_SQL).
# pdx: per person and disease, the first label date and the number of distinct dates;
# a concept with several labels in one disease's closure still gives one row. HEAD reads
# `links_head` (also the ancestor labels), the others `links` (label targets only).
_RES = """links AS (SELECT lk.concept_id, lk.label, lk.step + 1 AS step FROM {t:links} lk),
src_keys AS (SELECT DISTINCT concept_id FROM links WHERE step = 1),
res AS (
  SELECT c.person_id, c.d, l.label
  FROM cond c JOIN links l ON l.concept_id = c.src AND l.step = 1
  UNION ALL
  SELECT c.person_id, c.d, l.label
  FROM cond c
  LEFT JOIN src_keys x ON x.concept_id = c.src
  JOIN links l ON l.concept_id = c.std AND l.step > 1
  WHERE x.concept_id IS NULL),
pdx AS (
  SELECT r.person_id, ld.d_idx, MIN(r.d) AS first_dx, COUNT(DISTINCT r.d) AS n_dates
  FROM res r JOIN {t:ld} ld ON ld.label = r.label
  GROUP BY r.person_id, ld.d_idx)"""

# cases: rule 1 = label codes on >= 1 date, rule 2 = on >= 2 distinct dates; newc: first
# dx on or after the cutoff; newp: their persons (cuts every later scan down to them).
_CASES = """rules AS (SELECT CAST(1 AS INT64) AS rule UNION ALL SELECT CAST(2 AS INT64) AS rule),
cases AS (
  SELECT pdx.person_id, pdx.d_idx, r.rule, pdx.first_dx
  FROM pdx CROSS JOIN rules r
  WHERE pdx.n_dates >= r.rule),
newc AS (SELECT person_id, d_idx, rule FROM cases WHERE first_dx >= {p:cutoff}),
newp AS (SELECT DISTINCT person_id FROM newc)"""

BASE_CTES = ",\n".join([_COND, _RES, _CASES])
HEAD_BASE_CTES = BASE_CTES.replace("{t:links}", "{t:links_head}")

# The phenotype tags: each concept the HPO SSSOM maps directly to a term Y (`yt`), and
# its OMOP descendants, kept to standard Condition concepts exactly as HPO_DESC_SQL does
# (self rows added; concept_ancestor may lack them). Expanding here rather than shipping
# the expanded map keeps the request small.
_YTX = """ytx AS (
  SELECT u.concept_id, u.y_idx
  FROM (
    SELECT ca.descendant_concept_id AS concept_id, m.y_idx
    FROM {t:yt} m JOIN {t:concept_ancestor} ca ON ca.ancestor_concept_id = m.concept_id
    UNION ALL
    SELECT m.concept_id, m.y_idx FROM {t:yt} m) u
  JOIN {t:concept} c ON c.concept_id = u.concept_id
  WHERE c.standard_concept = 'S' AND c.domain_id = 'Condition'
  GROUP BY u.concept_id, u.y_idx)"""

# The (disease, askable X, tag Y) triples, rebuilt from their two factors inside the query.
_DXY = """dxy AS (
  SELECT a.d_idx, a.x_idx, b.y_idx
  FROM {t:dx} a JOIN {t:xy} b ON b.x_idx = a.x_idx)"""

_DOMAINS = (  # name, code, table, concept column, date column
    ("condition", 1, None, None, None),
    ("drug", 2, "drug_exposure", "drug_concept_id", "drug_exposure_start_date"),
    ("measurement", 3, "measurement", "measurement_concept_id", "measurement_date"),
    ("procedure", 4, "procedure_occurrence", "procedure_concept_id", "procedure_date"),
)
_RICH_K = (1, 5, 20)

# Records before the cutoff of the new cases' persons, one scan per table: the five
# domains' date-filtered rows as ONE union, joined to `newp` once (BigQuery inlines a CTE
# at every reference, so each extra `newp` reference re-runs the case chain). `rich`
# has a row for every person with any such record (visits and concept 0 included), i.e.
# it is also the `known` set, and counts distinct non-zero concepts per domain. Only
# YIELD_SQL needs it; HEAD and SIGNAL count persons with a condition row before the
# cutoff, who are known by definition.
_RICH = ("""pre AS (
  SELECT u.person_id, u.dom, u.cid
  FROM (
    SELECT c.person_id, 1 AS dom, c.std AS cid
    FROM cond c
    WHERE c.d < {p:cutoff}"""
         + "".join(f"""
    UNION ALL
    SELECT t.person_id, {code} AS dom, t.{ccol} AS cid
    FROM {{t:{table}}} t
    WHERE CAST(t.{dcol} AS DATE) < {{p:cutoff}}""" for _, code, table, ccol, dcol in _DOMAINS[1:])
         + """
    UNION ALL
    SELECT t.person_id, 0 AS dom, 0 AS cid
    FROM {t:visit_occurrence} t
    WHERE CAST(t.visit_start_date AS DATE) < {p:cutoff}) u
  JOIN newp n ON n.person_id = u.person_id),
rich AS (
  SELECT person_id,"""
         + ",".join(f"""
    COUNT(DISTINCT CASE WHEN dom = {code} AND cid <> 0 THEN cid END) AS n_{name}"""
                    for name, code, *_ in _DOMAINS)
         + """
  FROM pre
  GROUP BY person_id)""")


def _count(cond: str, alias: str) -> str:
    return f"CAST(SUM(CASE WHEN {cond} THEN 1 ELSE 0 END) AS INT64) AS {alias}"


_NEW = "c.first_dx >= {p:cutoff}"

# Per (d_idx, rule): cases; new (first dx on/after the cutoff); new_known (also a record
# before the cutoff: a `rich` row); {domain}_{k}: new known cases with >= k distinct
# concepts of that domain before the cutoff. The case chain runs twice: in `cases` here
# and under `newp` in `pre`.
YIELD_SQL = ("WITH " + BASE_CTES + ",\n" + _RICH + """
SELECT c.d_idx, c.rule,
  CAST(COUNT(*) AS INT64) AS cases,
  """ + _count(_NEW, "`new`") + """,
  """ + _count(f"{_NEW} AND r.person_id IS NOT NULL", "new_known") + "".join(
    f""",
  """ + _count(f"{_NEW} AND COALESCE(r.n_{name}, 0) >= {k}", f"{name}_{k}")
    for name, *_ in _DOMAINS for k in _RICH_K) + """
FROM cases c
LEFT JOIN rich r ON r.person_id = c.person_id
GROUP BY c.d_idx, c.rule
""")

# Per (d_idx, rule, dist_bin): new cases with a label of a Mondo ancestor of D (`anc`,
# nearest distance) on a record before the cutoff.
HEAD_SQL = "WITH " + HEAD_BASE_CTES + """,
ah AS (
  SELECT r.person_id, a.d_idx, MIN(a.dist) AS dist
  FROM res r
  JOIN newp n ON n.person_id = r.person_id
  JOIN {t:anc} a ON a.label = r.label
  WHERE r.d < {p:cutoff}
  GROUP BY r.person_id, a.d_idx),
hb AS (
  SELECT c.d_idx, c.rule,
         CASE WHEN ah.dist = 1 THEN '1' WHEN ah.dist = 2 THEN '2' ELSE '3+' END AS dist_bin
  FROM newc c JOIN ah ON ah.person_id = c.person_id AND ah.d_idx = c.d_idx)
SELECT d_idx, rule, dist_bin, CAST(COUNT(*) AS INT64) AS n
FROM hb
GROUP BY d_idx, rule, dist_bin
"""

# Per (d_idx, rule): n_cond = new cases with a condition row before the cutoff (the
# signal denominator, matching the background's); n_x1 / n_x3 = those with >= 1 / >= 3
# distinct askable phenotypes X of D on such rows (record std concept -> Y via ytx ->
# (D, X) via dxy). The outer joins keep persons whose rows tag no phenotype (nx = 0).
SIGNAL_SQL = "WITH " + BASE_CTES + ",\n" + _YTX + ",\n" + _DXY + """,
py AS (
  SELECT DISTINCT c.person_id, ytx.y_idx
  FROM cond c
  JOIN newp n ON n.person_id = c.person_id
  LEFT JOIN ytx ON ytx.concept_id = c.std
  WHERE c.d < {p:cutoff}),
px AS (
  SELECT c.person_id, c.d_idx, c.rule, COUNT(DISTINCT x.x_idx) AS nx
  FROM newc c
  JOIN py ON py.person_id = c.person_id
  LEFT JOIN dxy x ON x.d_idx = c.d_idx AND x.y_idx = py.y_idx
  GROUP BY c.person_id, c.d_idx, c.rule)
SELECT d_idx, rule,
  CAST(COUNT(*) AS INT64) AS n_cond,
  """ + _count("nx >= 1", "n_x1") + """,
  """ + _count("nx >= 3", "n_x3") + """
FROM px
GROUP BY d_idx, rule
"""

# Background, rule-free. Persons in the bg sample (cond is cut to it, so pdx sees every
# record of exactly those persons) with a condition record before the cutoff; for D,
# those with no label of D on any date. den = all of them minus D's cases among them;
# n_x1 / n_x3 as in SIGNAL_SQL. One row per disease in `ld` or `dx`.
BG_SQL = ("WITH " + _COND.replace("{sample}", "{sample} {bg_sample}") + ",\n" + _RES
          + ",\n" + _YTX + ",\n" + _DXY + """,
bgp AS (SELECT DISTINCT person_id FROM cond WHERE d < {p:cutoff}),
tot AS (SELECT COUNT(*) AS n FROM bgp),
dset AS (
  SELECT d_idx FROM (
    SELECT l1.d_idx FROM {t:ld} l1 UNION ALL SELECT l2.d_idx FROM {t:dx} l2) u
  GROUP BY d_idx),
bdx AS (
  SELECT pdx.d_idx, COUNT(*) AS n
  FROM pdx JOIN bgp b ON b.person_id = pdx.person_id
  GROUP BY pdx.d_idx),
bpy AS (
  SELECT DISTINCT c.person_id, ytx.y_idx
  FROM cond c JOIN ytx ON ytx.concept_id = c.std
  WHERE c.d < {p:cutoff}),
bpx AS (
  SELECT b.person_id, x.d_idx, COUNT(DISTINCT x.x_idx) AS nx
  FROM bpy b
  JOIN dxy x ON x.y_idx = b.y_idx
  LEFT JOIN pdx ON pdx.person_id = b.person_id AND pdx.d_idx = x.d_idx
  WHERE pdx.person_id IS NULL
  GROUP BY b.person_id, x.d_idx),
bx AS (
  SELECT d_idx,
    SUM(CASE WHEN nx >= 1 THEN 1 ELSE 0 END) AS n_x1,
    SUM(CASE WHEN nx >= 3 THEN 1 ELSE 0 END) AS n_x3
  FROM bpx
  GROUP BY d_idx)
SELECT s.d_idx,
  CAST(t.n - COALESCE(b.n, 0) AS INT64) AS den,
  CAST(COALESCE(x.n_x1, 0) AS INT64) AS n_x1,
  CAST(COALESCE(x.n_x3, 0) AS INT64) AS n_x3
FROM dset s
CROSS JOIN tot t
LEFT JOIN bdx b ON b.d_idx = s.d_idx
LEFT JOIN bx x ON x.d_idx = s.d_idx
""")


JOBS = (("yield", YIELD_SQL), ("head", HEAD_SQL), ("signal", SIGNAL_SQL), ("bg", BG_SQL))


def request_sizes(lookups: dict, cutoff: dt.date, *, cdr: str, sample_pct: int | None,
                  bg_sample_pct: int | None) -> dict[str, dict[str, int]]:
    """Per job of `run_queries`, `request_bytes` of its BigQuery request (pure: builds the
    text and parameters as `bigquery_runner` would, sends nothing)."""
    params = {"cutoff": ("DATE", cutoff)}
    out = {}
    for name, sql in JOBS:
        text, qp = bigquery_job(sql, lookups, params, cdr=cdr, sample_pct=sample_pct,
                                bg_sample_pct=bg_sample_pct)
        out[name] = request_bytes(text, qp)
    return out


def check_request_sizes(sizes: dict[str, dict[str, int]], max_mb: float) -> None:
    """RuntimeError naming the first job over `max_mb` MB and its largest lookup."""
    for name, sz in sizes.items():
        _check_request(f"twentyq {name}", sz, max_mb)


def run_queries(run: Runner, lookups: dict, cutoff: dt.date) -> dict[str, pd.DataFrame]:
    """The four aggregate queries: {"yield", "head", "signal", "bg"} -> frame."""
    params = {"cutoff": ("DATE", cutoff)}
    return {name: run(sql, lookups, params, f"twentyq {name}") for name, sql in JOBS}
