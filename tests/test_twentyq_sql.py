import datetime as dt

import pandas as pd
import pytest

from audits import twentyq_sql as sq
from tests.twentyq_world import (CUTOFF, cdr_tables, duckdb_runner, only_persons, world,
                                 world_lookups)

CUT = {"cutoff": ("DATE", CUTOFF)}
NP, NPC = 0, 1


# ---- packing ------------------------------------------------------------------------

def test_pack_roundtrip():
    df = pd.DataFrame({"concept_id": [0, 2_100_000_123, 2 ** 34 - 1],
                       "label": [300, 2 ** 24 - 1, 0], "step": [0, 1, 3]})
    ints = sq.pack(df, sq.LINKS)
    assert all(isinstance(i, int) and 0 <= i < 2 ** 63 for i in ints)
    back = sq.unpack(ints, sq.LINKS)
    assert list(back.columns) == ["concept_id", "label", "step"]
    assert (back.dtypes == "int64").all()
    pd.testing.assert_frame_equal(back, df.astype("int64"))
    # low bits last: LINKS matches aou-on-mondo's (concept * 2^24 + label) * 4 + step
    assert sq.pack(pd.DataFrame({"concept_id": [7], "label": [5], "step": [2]}), sq.LINKS) == [
        ((7 << 24) + 5) * 4 + 2]


def test_pack_empty():
    df = pd.DataFrame({"d_idx": pd.Series([], dtype="int64"),
                       "x_idx": pd.Series([], dtype="int64")})
    assert sq.pack(df, sq.DX) == []
    back = sq.unpack([], sq.DX)
    assert list(back.columns) == ["d_idx", "x_idx"] and len(back) == 0


def test_pack_overflow_names_field():
    df = pd.DataFrame({"concept_id": [2 ** 34], "y_idx": [0]})
    with pytest.raises(ValueError, match="concept_id"):
        sq.pack(df, sq.YT)
    with pytest.raises(ValueError, match="d_idx"):
        sq.pack(pd.DataFrame({"label": [1], "d_idx": [65_536]}), sq.LD)
    with pytest.raises(ValueError, match="dist"):
        sq.pack(pd.DataFrame({"label": [1], "d_idx": [0], "dist": [-1]}), sq.ANC)


def test_mondo_int():
    assert sq.mondo_int("MONDO:0012345") == 12345
    with pytest.raises(ValueError):
        sq.mondo_int("HP:0000001")


def test_query_lookups_encode_world():
    lk = world_lookups(world())
    assert set(lk) == {"links", "links_head", "ld", "anc", "yt", "dx", "xy"}
    links, spec = lk["links"]
    assert spec == sq.LINKS and lk["links_head"][1] == sq.LINKS
    got = set(map(tuple, links[["concept_id", "label", "step"]].values.tolist()))
    assert (555, 300, 0) in got and (800, 200, 1) in got and (900, 300, 1) in got
    assert (700, 100, 3) not in got          # A is neither a label nor an ancestor here
    lk1 = world_lookups(world(), top_depth=1)
    got1 = set(map(tuple, lk1["links"][0].values.tolist()))
    head1 = set(map(tuple, lk1["links_head"][0].values.tolist()))
    assert (700, 100, 3) not in got1         # ... A is an ancestor of NP and NPC here:
    assert (700, 100, 3) in head1            # only HEAD carries ancestor-only labels
    assert got1 < head1
    # the directly mapped concepts, not their OMOP descendants; Q (y 2) is in no askable
    # phenotype, so its concept 900 is dropped
    assert sorted(map(tuple, lk["yt"][0].values.tolist())) == [(100, 0), (200, 1)]
    assert sorted(map(tuple, lk["dx"][0].values.tolist())) == [(NP, 0), (NPC, 0), (NPC, 1)]
    assert sorted(map(tuple, lk["xy"][0].values.tolist())) == [(0, 0), (1, 1)]
    ld = set(map(tuple, lk["ld"][0][["label", "d_idx"]].values.tolist()))
    assert ld == {(200, NP), (300, NP), (300, NPC)}
    assert set(map(tuple, lk["anc"][0][["label", "d_idx", "dist"]].values.tolist())) == {
        (200, NPC, 1)}


def test_query_lookups_keep_every_source_key():
    links = pd.DataFrame([(999, "MONDO:0000100", 1), (700, "MONDO:0000100", 4),
                          (900, "MONDO:0000300", 2)], columns=["concept_id", "mondo_id", "step"])
    lt = pd.DataFrame({"mondo_id": ["MONDO:0000300"], "d_idx": [0]})
    at = pd.DataFrame({"mondo_id": pd.Series([], dtype=object),
                       "d_idx": pd.Series([], dtype="int64"), "dist": pd.Series([], dtype="int64")})
    yt = pd.DataFrame({"concept_id": [5], "y_idx": [0]})
    dx = pd.DataFrame({"d_idx": [0], "x_idx": [0]})
    xy = pd.DataFrame({"x_idx": [0], "y_idx": [0]})
    lk = sq.query_lookups(links, lt, at, yt, dx, xy)
    # a source key to an unrelated label still blocks its record's standard links
    assert sorted(map(tuple, lk["links"][0].values.tolist())) == [(900, 300, 1), (999, 100, 0)]
    assert sorted(map(tuple, lk["links_head"][0].values.tolist())) == [
        (900, 300, 1), (999, 100, 0)]


def test_query_lookups_fail_before_any_query():
    w = world()
    lk = world_lookups(w)
    big = lk["yt"][0].copy()
    big.loc[0, "concept_id"] = 2 ** 34
    with pytest.raises(ValueError, match="concept_id"):
        sq.query_lookups(w.links, pd.DataFrame({"mondo_id": ["MONDO:0000300"], "d_idx": [0]}),
                         pd.DataFrame({"mondo_id": [], "d_idx": [], "dist": []}), big,
                         lk["dx"][0], lk["xy"][0])


def test_unpack_sql_matches_python_on_duckdb():
    duckdb = pytest.importorskip("duckdb")
    df = pd.DataFrame({"concept_id": [1, 2_100_000_123, 2 ** 34 - 1],
                       "label": [300, 2 ** 24 - 1, 0], "step": [0, 1, 3]})
    ints = sq.pack(df, sq.LINKS)
    text = sq.unpack_sql("lk", sq.LINKS)
    assert "UNNEST(@lk) AS k" in text
    arr = ", ".join(str(i) for i in ints)
    text = text.replace("UNNEST(@lk) AS k",
                        f"(SELECT UNNEST([{arr}]::BIGINT[]) AS k) AS u")
    con = duckdb.connect()
    con.execute("CREATE MACRO div(a, b) AS a // b")   # BigQuery's integer DIV
    got = con.execute(f"SELECT * FROM {text} ORDER BY concept_id").df().astype("int64")
    pd.testing.assert_frame_equal(got, df.astype("int64"))


# ---- text: placeholders, samples, BigQuery parse -------------------------------------

def test_sample_clause():
    assert sq.sample_clause(None) == ""
    assert sq.sample_clause(0) == ""
    assert sq.sample_clause(5) == (
        "AND MOD(ABS(FARM_FINGERPRINT(CAST(person_id AS STRING))), 100) < 5")
    assert "CAST(c.person_id AS STRING)" in sq.sample_clause(5, "c.person_id")
    with pytest.raises(ValueError):
        sq.sample_clause(101)


def test_fill_placeholders():
    out = sq.fill("SELECT * FROM {t:a} WHERE d < {p:cutoff} {sample} {bg_sample}",
                  {"a": "tab_a"}, {"cutoff": "@cutoff"}, sample="AND s", bg_sample="AND b")
    assert out == "SELECT * FROM tab_a WHERE d < @cutoff AND s AND b"
    assert sq.fill("{t:a} {sample}", {"a": "x"}, {}) == "x "
    with pytest.raises(KeyError, match="missing"):
        sq.fill("{t:missing}", {}, {})
    with pytest.raises(KeyError, match="x1"):
        sq.fill("{t:a} {x1}", {"a": "x"}, {})


QUERIES = {"yield": "YIELD_SQL", "head": "HEAD_SQL", "signal": "SIGNAL_SQL", "bg": "BG_SQL"}


def _bq_text(template, lookups, **kw):
    sqlglot = pytest.importorskip("sqlglot")
    text, params = sq.bigquery_job(template, lookups, CUT, cdr="proj.ds", **kw)
    sqlglot.parse_one(text, read="bigquery")
    return text, params


def test_unpack_sql_parses_as_bigquery():
    sqlglot = pytest.importorskip("sqlglot")
    for spec in (sq.LINKS, sq.LD, sq.ANC, sq.YT, sq.DX, sq.XY, sq.HPOC):
        sqlglot.parse_one(f"SELECT * FROM {sq.unpack_sql('p', spec)}", read="bigquery")


@pytest.mark.parametrize("name", sorted(QUERIES))
def test_queries_parse_as_bigquery(name):
    lk = world_lookups(world())
    text, params = _bq_text(getattr(sq, QUERIES[name]), lk, sample_pct=1, bg_sample_pct=10)
    assert "`proj.ds.condition_occurrence`" in text and "@cutoff" in text
    assert "{" not in text and "FARM_FINGERPRINT" in text
    assert params["cutoff"] == ("DATE", CUTOFF)
    links = "links_head" if name == "head" else "links"
    assert params[links][0] == "INT64" and params["ld"][0] == "INT64"
    assert set(params) & {"links", "links_head"} == {links}
    for k, (t, v) in params.items():   # every lookup is one packed INT64 array
        if k != "cutoff":
            assert t == "INT64" and isinstance(v, list) and f"UNNEST(@{k})" in text
    assert "IN UNNEST" not in text


def test_hpo_desc_parses_as_bigquery():
    lk = sq.hpoc_lookup([100, 200, 900])
    text, params = _bq_text(sq.HPO_DESC_SQL, lk)
    assert "`proj.ds.concept_ancestor`" in text and set(params) == {"hpoc"}
    assert params["hpoc"] == ("INT64", [100, 200, 900])


def test_bigquery_job_unknown_table_is_an_error():
    with pytest.raises(KeyError, match="nonsense"):
        sq.bigquery_job("SELECT * FROM {t:nonsense}", {}, {}, cdr="proj.ds",
                        sample_pct=None, bg_sample_pct=None)


def test_bigquery_runner_calls_guarded_query(monkeypatch):
    seen = {}

    def fake(client, sql, params, *, max_gb, timeout_min, label, stats):
        seen.update(client=client, sql=sql, params=params, max_gb=max_gb,
                    timeout_min=timeout_min, label=label)
        return pd.DataFrame({"x": [1]})

    monkeypatch.setattr(sq, "guarded_query", fake)
    stats = {}
    run = sq.bigquery_runner("CLIENT", "proj.ds", sample_pct=None, bg_sample_pct=10,
                             max_gb=50, timeout_min=5, stats=stats)
    out = run(sq.BG_SQL, world_lookups(world()), CUT, "bg")
    assert list(out["x"]) == [1]
    assert seen["client"] == "CLIENT" and seen["label"] == "bg" and seen["max_gb"] == 50
    assert "< 10" in seen["sql"] and set(seen["params"]) == {"cutoff", "links", "ld", "yt",
                                                             "dx", "xy"}
    assert "`proj.ds.concept_ancestor`" in seen["sql"]   # yt is expanded in the query


# ---- DuckDB semantics ------------------------------------------------------------------

@pytest.fixture
def duck():
    pytest.importorskip("duckdb")

    def go(sql, persons=None, top_depth=2, lookups=None, **kw):
        t = cdr_tables()
        if persons is not None:
            t = only_persons(t, persons)
        lk = lookups if lookups is not None else world_lookups(world(), top_depth)
        return duckdb_runner(t, **kw)(sql, lk, CUT, "test")
    return go


def _row(df, **key):
    m = df
    for k, v in key.items():
        m = m[m[k] == v]
    assert len(m) == 1, f"expected one row for {key}, got {len(m)}"
    return m.iloc[0]


def test_yield_counts_new_and_rules(duck):
    y = duck(sq.YIELD_SQL, persons=[1, 2, 3, 4])
    cols = ["d_idx", "rule", "cases", "new", "new_known"] + [
        f"{d}_{k}" for d in ("condition", "drug", "measurement", "procedure")
        for k in (1, 5, 20)]
    assert list(y.columns) == cols
    assert all(str(t) == "int64" for t in y.dtypes)
    r1 = _row(y, d_idx=NPC, rule=1)
    assert (r1.cases, r1.new, r1.new_known) == (4, 3, 2)   # 3 not new; 4 not known
    assert (r1.condition_1, r1.condition_5, r1.condition_20) == (1, 1, 0)
    assert (r1.drug_1, r1.drug_5) == (1, 0)                 # 2003 is after the cutoff
    assert r1.measurement_1 == 0                            # concept 0 ignored
    assert r1.procedure_1 == 1
    r2 = _row(y, d_idx=NPC, rule=2)
    assert (r2.cases, r2.new, r2.new_known, r2.condition_5) == (2, 1, 1, 1)


def test_yield_new_on_cutoff_day(duck):
    y = duck(sq.YIELD_SQL, persons=[9])
    r = _row(y, d_idx=NPC, rule=1)
    assert (r.cases, r.new, r.new_known, r.condition_1) == (1, 1, 1, 1)


def test_yield_source_key_wins(duck):
    y = duck(sq.YIELD_SQL, persons=[6])
    assert _row(y, d_idx=NP, rule=1).cases == 1
    assert y[y["d_idx"] == NPC]["cases"].sum() == 0


def test_one_person_counts_once_with_fanout(duck):
    y = duck(sq.YIELD_SQL, persons=[7])
    assert _row(y, d_idx=NP, rule=1).cases == 1
    assert _row(y, d_idx=NPC, rule=1).cases == 1
    y = duck(sq.YIELD_SQL, persons=[1])          # NP via 800 and via NPC's 900: once
    assert _row(y, d_idx=NP, rule=1).cases == 1


def test_yield_sample(duck):
    y = duck(sq.YIELD_SQL, persons=[1, 2, 3, 4], sample_pct=3)   # persons 1, 2
    assert _row(y, d_idx=NPC, rule=1).cases == 2


def test_head_nearest_distance(duck):
    h = duck(sq.HEAD_SQL, persons=[1, 2, 3, 4])
    assert list(h.columns) == ["d_idx", "rule", "dist_bin", "n"]
    npc = h[h["d_idx"] == NPC]
    assert sorted(zip(npc["rule"], npc["dist_bin"], npc["n"])) == [(1, "1", 1), (2, "1", 1)]
    # person 2's NP code is after the cutoff: not a head start


def test_head_bins_with_more_ancestors(duck):
    h = duck(sq.HEAD_SQL, persons=[1, 9], top_depth=1)   # A (dist 2) now counts
    npc = h[(h["d_idx"] == NPC) & (h["rule"] == 1)]
    assert sorted(zip(npc["dist_bin"], npc["n"])) == [("1", 1), ("2", 1)]   # 1 nearest = 1
    lk = world_lookups(world(), top_depth=1)
    lk["anc"] = (pd.DataFrame({"label": [100], "d_idx": [NPC], "dist": [5]}), sq.ANC)
    h = duck(sq.HEAD_SQL, persons=[9], lookups=lk)
    assert list(zip(h["d_idx"], h["rule"], h["dist_bin"], h["n"])) == [(NPC, 1, "3+", 1)]


def test_signal_counts_distinct_phenotypes(duck):
    s = duck(sq.SIGNAL_SQL, persons=[1, 2, 3, 4])
    assert list(s.columns) == ["d_idx", "rule", "n_cond", "n_x1", "n_x3"]
    r = _row(s, d_idx=NPC, rule=1)
    assert (r.n_cond, r.n_x1, r.n_x3) == (1, 1, 0)   # X (via 101 -> Y) and Z: 2 distinct
    assert all(str(t) == "int64" for t in s.dtypes)


def test_signal_denominator_is_new_cases_with_a_condition_row(duck):
    # person 9: new NPC (and NP) case whose only earlier condition is A (700), no
    # phenotype; persons 2 and 4 are new but have no condition row before the cutoff
    s = duck(sq.SIGNAL_SQL, persons=[1, 2, 3, 4, 9])
    r = _row(s, d_idx=NPC, rule=1)
    assert (r.n_cond, r.n_x1, r.n_x3) == (2, 1, 0)
    r = _row(s, d_idx=NPC, rule=2)
    assert (r.n_cond, r.n_x1) == (1, 1)
    r = _row(s, d_idx=NP, rule=1)
    assert (r.n_cond, r.n_x1) == (1, 0)
    y = duck(sq.YIELD_SQL, persons=[1, 2, 3, 4, 9])
    for d, rule in ((NPC, 1), (NPC, 2), (NP, 1)):   # condition_1 ⊆ n_cond ⊆ new_known
        yr, sr = _row(y, d_idx=d, rule=rule), _row(s, d_idx=d, rule=rule)
        assert yr.condition_1 <= sr.n_cond <= yr.new_known


def test_bg_excludes_cases(duck):
    b = duck(sq.BG_SQL)
    assert list(b.columns) == ["d_idx", "den", "n_x1", "n_x3"]
    # background: persons with a condition row before the cutoff = 1, 3, 5, 8, 9;
    # 1, 3 and 9 are cases of both NP and NPC.
    r = _row(b, d_idx=NPC)
    assert (r.den, r.n_x1, r.n_x3) == (2, 1, 0)   # person 5 (X), not person 1
    r = _row(b, d_idx=NP)
    assert (r.den, r.n_x1, r.n_x3) == (2, 1, 0)
    assert all(str(t) == "int64" for t in b.dtypes)


def test_bg_sample(duck):
    b = duck(sq.BG_SQL, bg_sample_pct=5)   # persons 1..4: background 1, 3, both cases
    r = _row(b, d_idx=NPC)
    assert (r.den, r.n_x1) == (0, 0)


def test_hpo_desc_vocabulary(duck):
    d = duck(sq.HPO_DESC_SQL, lookups=sq.hpoc_lookup([100, 200, 900]))
    assert list(d.columns) == ["concept_id", "descendant_id"]
    got = sorted(map(tuple, d.astype("int64").values.tolist()))
    assert got == [(100, 100), (100, 101), (200, 200), (900, 900)]   # 900: self row added


def test_run_queries_returns_the_four(duck):
    t = cdr_tables()
    out = sq.run_queries(duckdb_runner(t), world_lookups(world()), CUTOFF)
    assert set(out) == {"yield", "head", "signal", "bg"}
    assert "new" in out["yield"].columns


def test_signal_and_bg_expand_mapped_concepts_in_the_query(duck):
    # yt ships 100 (-> Y) only; its standard Condition descendant 101 matches through
    # concept_ancestor, its Drug-domain (102) and non-standard (103) descendants do not
    t = cdr_tables()
    extra = pd.DataFrame(
        [(10, 900, 0, "2024-01-01"), (10, 101, 0, "2023-01-01"),
         (11, 900, 0, "2024-01-01"), (11, 102, 0, "2023-01-01"), (11, 103, 0, "2023-02-01"),
         (12, 101, 0, "2023-01-01"), (13, 102, 0, "2023-01-01")],
        columns=t["condition_occurrence"].columns)
    extra["condition_start_date"] = pd.to_datetime(extra["condition_start_date"])
    t["condition_occurrence"] = pd.concat([t["condition_occurrence"], extra],
                                          ignore_index=True).astype(
        {"person_id": "int64", "condition_concept_id": "int64",
         "condition_source_concept_id": "int64"})
    t = only_persons(t, [10, 11, 12, 13])
    lk = world_lookups(world())
    assert 101 not in set(lk["yt"][0]["concept_id"])
    s = duckdb_runner(t)(sq.SIGNAL_SQL, lk, CUT, "test")
    r = _row(s, d_idx=NPC, rule=1)
    assert (r.n_x1, r.n_x3) == (1, 0)          # person 10 only
    b = duckdb_runner(t)(sq.BG_SQL, lk, CUT, "test")
    r = _row(b, d_idx=NPC)
    assert (r.den, r.n_x1) == (2, 1)           # persons 12 and 13; 12 has X via 101


# ---- request size -------------------------------------------------------------------

def test_param_json_mirrors_client_wire_format():
    rep = sq.param_api_repr("lk", "INT64", [7, 123])
    assert rep == {"parameterType": {"type": "ARRAY", "arrayType": {"type": "INT64"}},
                   "parameterValue": {"arrayValues": [{"value": "7"}, {"value": "123"}]},
                   "name": "lk"}
    assert sq.param_api_repr("cutoff", "DATE", CUTOFF) == {
        "parameterType": {"type": "DATE"}, "parameterValue": {"value": "2023-10-01"},
        "name": "cutoff"}
    import json
    sizes = sq.request_bytes("SELECT 1", {"lk": ("INT64", [7, 123]),
                                          "cutoff": ("DATE", CUTOFF)})
    assert sizes["lk"] == len(json.dumps(rep))
    assert sizes["query"] == len(json.dumps("SELECT 1"))
    assert sizes["total"] == sizes["lk"] + sizes["query"] + sizes["cutoff"]


def test_request_sizes_cover_every_job_and_lookup():
    sizes = sq.request_sizes(world_lookups(world()), CUTOFF, cdr="proj.ds", sample_pct=None,
                             bg_sample_pct=10)
    assert set(sizes) == {"yield", "head", "signal", "bg"}
    assert "links_head" in sizes["head"] and "links" not in sizes["head"]
    assert {"links", "ld", "yt", "dx", "xy"} <= set(sizes["signal"])
    assert all(s["total"] > s["query"] > 0 for s in sizes.values())
    sq.check_request_sizes(sizes, 9)            # tiny: passes
    with pytest.raises(RuntimeError, match=r"signal.*--max-request-mb") as e:
        sizes["signal"]["xy"] = 9_500_000
        sizes["signal"]["total"] += 9_500_000
        sq.check_request_sizes(sizes, 9)
    assert "xy" in str(e.value)


def test_bigquery_runner_refuses_oversize_request(monkeypatch):
    called = []
    monkeypatch.setattr(sq, "guarded_query", lambda *a, **k: called.append(1))
    run = sq.bigquery_runner("CLIENT", "proj.ds", sample_pct=None, bg_sample_pct=10,
                             max_gb=50, timeout_min=5, stats={}, max_request_mb=0.001)
    with pytest.raises(RuntimeError, match="--max-request-mb"):
        run(sq.BG_SQL, world_lookups(world()), CUT, "twentyq bg")
    assert called == []


def _inlined_refs(text: str, target: str) -> int:
    """How many times `target` is evaluated when every CTE is inlined at each reference
    (BigQuery does not materialise CTEs)."""
    sqlglot = pytest.importorskip("sqlglot")
    from collections import Counter

    from sqlglot import exp
    tree = sqlglot.parse_one(text, read="bigquery")
    key = "with" if tree.args.get("with") is not None else "with_"   # sqlglot versions
    ctes = {c.alias: c.this for c in tree.args[key].expressions}
    body = tree.copy()
    body.set(key, None)

    def direct(node):
        return Counter(t.name for t in node.find_all(exp.Table) if t.name in ctes)

    def total(node):
        return sum(k * (1 if n == target else total(ctes[n])) for n, k in direct(node).items())
    return total(body)


def test_yield_evaluates_the_case_chain_at_most_twice():
    text, _ = sq.bigquery_job(sq.YIELD_SQL, world_lookups(world()), CUT, cdr="proj.ds")
    assert _inlined_refs(text, "pdx") <= 2
