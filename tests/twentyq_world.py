"""Toy world for the Twenty Questions audit tests (data only; extended by later tasks).

Mondo:  MONDO:0000001 (root) -> MONDO:0700096 -> A MONDO:0000100 (depth 2)
        -> NP MONDO:0000200 (3) -> NPC MONDO:0000300 (4)
HPO:    HP:0000001 -> X HP:0000010 -> Y HP:0000011;  Z HP:0000020;  Q HP:0000030
        (HP:0009999 is absent from hp.obo)
Links:  step 2 concept 800 -> NP, 900 -> NPC; step 4 concept 700 -> A;
        step 1 (SOURCE concept ids, ignored for standard sets): 555 -> NPC, 556 -> NP,
        557 -> NP and NPC (fan-out).
HPO rows: 100 -> Y (hpo); 200 -> Z (mondo-flagged); 900 -> Q (hpo; it is NPC's label concept).
OMOP descendants (self rows included): 100 -> {100, 101}; 200 -> {200}; 900 -> {900}.
Disorders (sorted by mondo_id, so d_idx 0 = NP, 1 = NPC).

CDR (`cdr_tables`, Task 5; cutoff 2023-10-01; condition rows are person: std/src date):
  1: 900 on 2024-01-05 and 2024-02-01 (NPC, two dates); before the cutoff 101 (Y), 200 (Z),
     800 (NP), 700 (A), 1001 (twice), 1002 = 6 distinct; 1003 on the cutoff day.
     Drugs 2001, 2002 before, 2003 after; measurement concept 0 before; procedure 3001 before.
  2: 900 on 2024-03-01 (NPC, one date), 800 on 2024-06-01, 101 (Y) on 2024-07-01; a visit
     before the cutoff only.
  3: 900 on 2022-05-01 and 2024-01-01 (case, not new).
  4: 900 on 2024-04-01; a visit ON the cutoff day (new, not known).
  5: 100 (Y) on 2023-01-01 (background, phenotype X).
  6: std 900 / src 556 on 2024-05-01 (the source key wins: NP, not NPC).
  7: src 557 on 2024-06-01 (fan-out to NP and NPC).
  8: 1001 on 2023-01-01 (background), 200 (Z) only after the cutoff.
  9: 900 on 2023-10-01 (first dx on the cutoff: new); 700 (A) on 2023-01-01.
"""
import datetime as dt
from types import SimpleNamespace

import pandas as pd

from rapidaudit.dismech import Disorder, Phenotype


def world() -> SimpleNamespace:
    child_adj = {
        "MONDO:0000001": ["MONDO:0700096"],
        "MONDO:0700096": ["MONDO:0000100"],
        "MONDO:0000100": ["MONDO:0000200"],
        "MONDO:0000200": ["MONDO:0000300"],
    }
    links = pd.DataFrame(
        [(800, "MONDO:0000200", 2), (900, "MONDO:0000300", 2),
         (700, "MONDO:0000100", 4), (555, "MONDO:0000300", 1), (556, "MONDO:0000200", 1),
         (557, "MONDO:0000200", 1), (557, "MONDO:0000300", 1)],
        columns=["concept_id", "mondo_id", "step"]).astype({"concept_id": "int64"})
    npc = Disorder("MONDO:0000300", "Niemann-Pick C", None, ("npc.yaml",), (
        Phenotype("HP:0000010", "X", "VERY_FREQUENT", False),
        Phenotype("HP:0000020", "Z", "OCCASIONAL", False),
        Phenotype("HP:0000030", "Q", "FREQUENT", True),
        Phenotype("HP:0009999", "Gone", "FREQUENT", False),
        Phenotype(None, "No id", None, False),
    ))
    np_ = Disorder("MONDO:0000200", "Niemann-Pick", None, ("np.yaml",), (
        Phenotype("HP:0000010", "X", "OCCASIONAL", False),
    ))
    parents = {"HP:0000001": [], "HP:0000010": ["HP:0000001"], "HP:0000011": ["HP:0000010"],
               "HP:0000020": ["HP:0000001"], "HP:0000030": ["HP:0000001"]}
    labels = {k: k for k in parents}
    hrows = pd.DataFrame(
        [(100, "HP:0000011", "hpo"), (200, "HP:0000020", "mondo"), (900, "HP:0000030", "hpo")],
        columns=["concept_id", "hp_id", "ladder_resolution"]).astype({"concept_id": "int64"})
    omop_desc = pd.DataFrame(
        [(100, 100), (100, 101), (200, 200), (900, 900)],
        columns=["concept_id", "descendant_id"]).astype("int64")
    return SimpleNamespace(
        child_adj=child_adj, links=links, disorders=sorted(
            [npc, np_], key=lambda d: d.mondo_id),
        hpo_labels=labels, hpo_parents=parents, hrows=hrows, omop_desc=omop_desc,
        d_ids=sorted([npc.mondo_id, np_.mondo_id]),
        label_ids=set(links["mondo_id"]))


def _d(s: str) -> pd.Timestamp:
    return pd.Timestamp(s)


def cdr_tables() -> dict[str, pd.DataFrame]:
    """Small CDR tables for the DuckDB runner (see the module docstring)."""
    cond = [  # person, std, src, date
        (1, 900, 0, "2024-01-05"), (1, 900, 0, "2024-02-01"),
        (1, 101, 0, "2022-06-01"), (1, 200, 0, "2022-07-01"), (1, 800, 0, "2022-03-01"),
        (1, 700, 0, "2022-04-01"), (1, 1001, 0, "2023-01-01"), (1, 1001, 0, "2023-02-01"),
        (1, 1002, 0, "2023-09-30"), (1, 1003, 0, "2023-10-01"),
        (2, 900, 0, "2024-03-01"), (2, 800, 0, "2024-06-01"), (2, 101, 0, "2024-07-01"),
        (3, 900, 0, "2022-05-01"), (3, 900, 0, "2024-01-01"),
        (4, 900, 0, "2024-04-01"),
        (5, 100, 0, "2023-01-01"),
        (6, 900, 556, "2024-05-01"),
        (7, 0, 557, "2024-06-01"),
        (8, 1001, 0, "2023-01-01"), (8, 200, 0, "2024-02-01"),
        (9, 900, 0, "2023-10-01"), (9, 700, 0, "2023-01-01"),
    ]
    co = pd.DataFrame(cond, columns=["person_id", "condition_concept_id",
                                     "condition_source_concept_id", "condition_start_date"])
    co["condition_start_date"] = co["condition_start_date"].map(_d)
    drug = pd.DataFrame([(1, 2001, _d("2023-01-01")), (1, 2002, _d("2023-02-01")),
                         (1, 2003, _d("2024-01-01"))],
                        columns=["person_id", "drug_concept_id", "drug_exposure_start_date"])
    meas = pd.DataFrame([(1, 0, _d("2023-01-01")), (2, 3500, _d("2024-02-01"))],
                        columns=["person_id", "measurement_concept_id", "measurement_date"])
    proc = pd.DataFrame([(1, 3001, _d("2023-03-01"))],
                        columns=["person_id", "procedure_concept_id", "procedure_date"])
    visit = pd.DataFrame([(1, 9201, _d("2023-01-01")), (2, 9201, _d("2023-05-01")),
                          (4, 9201, _d("2023-10-01"))],
                         columns=["person_id", "visit_concept_id", "visit_start_date"])
    concept = pd.DataFrame(
        [(100, "S", "Condition"), (101, "S", "Condition"), (102, "S", "Drug"),
         (103, None, "Condition"), (200, "S", "Condition"), (300, "S", "Condition"),
         (900, "S", "Condition")],
        columns=["concept_id", "standard_concept", "domain_id"])
    ca = pd.DataFrame(
        [(100, 100), (100, 101), (100, 102), (100, 103), (200, 200), (300, 300)],
        columns=["ancestor_concept_id", "descendant_concept_id"])   # 900's self row missing
    tables = {"condition_occurrence": co, "drug_exposure": drug, "measurement": meas,
              "procedure_occurrence": proc, "visit_occurrence": visit, "concept": concept,
              "concept_ancestor": ca}
    for t in tables.values():
        for c in t.columns:
            if c == "person_id" or c.endswith("concept_id"):
                t[c] = t[c].astype("int64")
    return tables


def only_persons(tables: dict[str, pd.DataFrame], persons) -> dict[str, pd.DataFrame]:
    """`tables` with the person-level ones cut to `persons`."""
    keep = set(persons)
    return {k: (t[t["person_id"].isin(keep)].reset_index(drop=True)
                if "person_id" in t.columns else t) for k, t in tables.items()}


def world_lookups(w: SimpleNamespace, top_depth: int = 2) -> dict:
    """The four queries' lookups built from the toy world by the real set builders."""
    from audits import twentyq_sets as ts
    from audits import twentyq_sql as sq
    from rapidaudit.hpo import children_of
    lt = ts.label_targets(w.d_ids, w.child_adj, w.label_ids)
    at = ts.ancestor_targets(w.d_ids, w.child_adj, w.label_ids, ts.mondo_depths(w.child_adj),
                             top_depth)
    kids = children_of(w.hpo_parents)
    pt = ts.phenotype_table(w.disorders, kids, set(w.hpo_labels), w.hrows, w.omop_desc,
                            ts.label_std_concepts(w.links, lt))
    yt, y_index = ts.y_tags(w.hrows, w.omop_desc)
    dxy, _ = ts.dxy_triples(pt, kids, y_index)
    return sq.query_lookups(w.links, lt, at, yt, dxy)


def _duck_sample(pct) -> str:
    return f"AND person_id % 100 < {int(pct)}" if pct else ""


def _duck_literal(kind: str, value) -> str:
    if kind == "DATE":
        return f"DATE '{value.isoformat()}'"
    if kind == "INT64":
        return str(int(value))
    raise ValueError(f"no DuckDB literal for {kind}")


def duckdb_runner(tables: dict[str, pd.DataFrame], *, sample_pct=None, bg_sample_pct=None):
    """A `twentyq_sql.Runner` on DuckDB: CDR frames registered under their names, each
    lookup registered as `lk_<name>` after a pack / unpack round trip, `{p:...}` as
    literals, samples as `person_id % 100 < pct`."""
    import duckdb

    from audits import twentyq_sql as sq

    def run(template, lookups, params, label):
        con = duckdb.connect()
        try:
            names = {}
            for name, frame in tables.items():
                con.register(name, frame)
                names[name] = name
            for name, (frame, spec) in lookups.items():
                con.register(f"lk_{name}", sq.unpack(sq.pack(frame, spec), spec))
                names[name] = f"lk_{name}"
            lits = {k: _duck_literal(t, v) for k, (t, v) in params.items()}
            sql = sq.fill(template, names, lits, sample=_duck_sample(sample_pct),
                          bg_sample=_duck_sample(bg_sample_pct))
            return con.execute(sql).df()
        finally:
            con.close()
    return run


CUTOFF = dt.date(2023, 10, 1)
