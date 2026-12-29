import json

import pandas as pd
import pytest

from audits import twentyq_feasibility as F
import re

from audits import twentyq_report as rep
from tests.test_twentyq_report import PERSON_COLS, small_counts_in_md
from tests.twentyq_world import cdr_tables, duckdb_runner, world


def _toy_mondo(w):
    ids = sorted({m for p, cs in w.child_adj.items() for m in [p, *cs]})
    nodes = pd.DataFrame({"id": ids, "category": "biolink:Disease", "name": ids,
                          "subsets": ["gard_rare" if i == "MONDO:0000300" else "" for i in ids]})
    edges = pd.DataFrame([(c, "biolink:subclass_of", p)
                          for p, cs in w.child_adj.items() for c in cs],
                         columns=["subject", "predicate", "object"])
    return edges, nodes


def _fake_inputs(monkeypatch, w, skips=None):
    edges, nodes = _toy_mondo(w)
    hpo_sssom = pd.DataFrame({"omop_concept_id": w.hrows["concept_id"].astype(str),
                              "object_id": w.hrows["hp_id"],
                              "ladder_resolution": w.hrows["ladder_resolution"]})
    empty = pd.DataFrame({"omop_concept_id": [], "object_id": [], "aou_rung": []})
    monkeypatch.setattr(F, "workspace_env", lambda: ("proj.fake_cdr", "billing"))
    monkeypatch.setattr(F, "load_mondo", lambda args: (edges, nodes))
    monkeypatch.setattr(F, "load_dismech", lambda args: (w.disorders, skips or {}))
    monkeypatch.setattr(F, "load_sssom", lambda args: (empty, empty, hpo_sssom))
    monkeypatch.setattr(F.sssom, "ladder_links", lambda m, c, h: w.links)
    monkeypatch.setattr(F, "load_hpo", lambda args: (w.hpo_labels, w.hpo_parents))


def _assert_no_small_counts(d, run):
    table = pd.read_csv(d / f"{run}_table.tsv", sep="\t", dtype=str, keep_default_na=False)
    for col in PERSON_COLS & set(table.columns):
        bad = [v for v in table[col] if re.fullmatch(r"(1[0-9]|[1-9])", v.replace(",", ""))]
        assert not bad, (col, bad)
    assert small_counts_in_md((d / f"{run}_report.md").read_text()) == []


def test_main_sample_run_names_and_banner(tmp_path, monkeypatch):
    w = world()
    _fake_inputs(monkeypatch, w)
    monkeypatch.setattr(F, "make_runner", lambda args, cdr, stats: duckdb_runner(
        cdr_tables(), sample_pct=args.sample_pct,
        bg_sample_pct=F.effective_bg_sample(args.sample_pct, args.bg_sample_pct)))
    out = tmp_path / "out"
    assert F.main(["--out-dir", str(out), "--sample-pct", "1"]) == 0
    d = out / "fake_cdr"
    run = "twentyq_2023-10-01_sample1"
    for suffix in ("_report.md", "_table.tsv", "_pooled.tsv", "_mapping.tsv", "_run.json"):
        assert (d / f"{run}{suffix}").exists(), suffix
    assert not (d / "twentyq_2023-10-01_report.md").exists()
    txt = (d / f"{run}_report.md").read_text()
    assert "**These counts are from a 1% sample of persons**" in txt
    assert "## Shortlist" not in txt
    pooled = pd.read_csv(d / f"{run}_pooled.tsv", sep="\t")
    assert "n_shortlisted" not in pooled.columns
    assert json.loads((d / f"{run}_run.json").read_text())["effective_bg_sample_pct"] == 1
    _assert_no_small_counts(d, run)


def test_main_end_to_end_with_fakes(tmp_path, monkeypatch):
    w = world()
    edges, nodes = _toy_mondo(w)
    hpo_sssom = pd.DataFrame({"omop_concept_id": w.hrows["concept_id"].astype(str),
                              "object_id": w.hrows["hp_id"],
                              "ladder_resolution": w.hrows["ladder_resolution"]})
    empty = pd.DataFrame({"omop_concept_id": [], "object_id": [], "aou_rung": []})
    seen = {}

    def fake_runner(args, cdr, stats):
        seen["sample"] = (args.sample_pct, args.bg_sample_pct)
        return duckdb_runner(cdr_tables())

    monkeypatch.setattr(F, "workspace_env", lambda: ("proj.fake_cdr", "billing"))
    monkeypatch.setattr(F, "load_mondo", lambda args: (edges, nodes))
    monkeypatch.setattr(F, "load_dismech", lambda args: (w.disorders, {"parse_error": 2}))
    monkeypatch.setattr(F, "load_sssom", lambda args: (empty, empty, hpo_sssom))
    # the toy world gives concept 900 both a standard_exact link and an HPO row (the real
    # release keeps them disjoint, which ladder_links checks): use the toy links directly
    monkeypatch.setattr(F.sssom, "ladder_links", lambda m, c, h: w.links)
    monkeypatch.setattr(F, "load_hpo", lambda args: (w.hpo_labels, w.hpo_parents))
    monkeypatch.setattr(F, "make_runner", fake_runner)

    out = tmp_path / "out"
    assert F.main(["--out-dir", str(out), "--min-rich", "1", "--min-askable-frequent", "1"]) == 0
    d = out / "fake_cdr"
    run = "twentyq_2023-10-01"
    for suffix in ("_report.md", "_table.tsv", "_pooled.tsv", "_mapping.tsv", "_run.json"):
        assert (d / f"{run}{suffix}").exists(), suffix
    table = pd.read_csv(d / f"{run}_table.tsv", sep="\t", dtype=str)
    for col in ("cases", "new", "new_known", "condition_1"):
        assert not table[col].isin([str(i) for i in range(1, 20)]).any()
    assert "bg_den" not in table.columns
    assert list(table.loc[table.mondo_id == "MONDO:0000300", "nested_in"]) == [
        "MONDO:0000200"] * 2
    _assert_no_small_counts(d, run)
    txt = (d / f"{run}_report.md").read_text()
    assert "parse_error 2" in txt and "rarity unknown: 0" in txt
    pooled = pd.read_csv(d / f"{run}_pooled.tsv", sep="\t")
    assert {"n_rich_1", "n_askable_frequent_1", "n_shortlisted"} <= set(pooled.columns)
    meta = json.loads((d / f"{run}_run.json").read_text())
    for k in ("dismech_commit", "aou_on_mondo_release", "hpo_version", "mondo_version"):
        assert meta["pins"][k]
    assert meta["skips"] == {"parse_error": 2} and meta["n_rare_unknown"] == 0
    assert meta["lookup_sizes"]["total"] > 0 and "links" in meta["lookup_sizes"]
    assert set(meta["request_bytes"]) == {"yield", "head", "signal", "bg"}
    assert meta["request_bytes"]["signal"]["xy"] > 0 and meta["args"]["max_request_mb"] == 9
    assert "Twenty Questions" in (d / f"{run}_report.md").read_text()


def test_run_name_and_effective_bg_sample(tmp_path, monkeypatch):
    assert F.run_name("2023-10-01", None) == "twentyq_2023-10-01"
    assert F.run_name("2023-10-01", 1) == "twentyq_2023-10-01_sample1"
    assert F.effective_bg_sample(1, 10) == 1
    assert F.effective_bg_sample(None, 10) == 10
    assert F.effective_bg_sample(1, None) == 1
    assert F.effective_bg_sample(None, None) is None


def test_oversize_request_is_refused_before_the_queries(tmp_path, monkeypatch):
    w = world()
    edges, nodes = _toy_mondo(w)
    hpo_sssom = pd.DataFrame({"omop_concept_id": w.hrows["concept_id"].astype(str),
                              "object_id": w.hrows["hp_id"],
                              "ladder_resolution": w.hrows["ladder_resolution"]})
    empty = pd.DataFrame({"omop_concept_id": [], "object_id": [], "aou_rung": []})
    labels = []

    def fake_runner(args, cdr, stats):
        inner = duckdb_runner(cdr_tables())

        def run(template, lookups, params, label):
            labels.append(label)
            return inner(template, lookups, params, label)
        return run

    monkeypatch.setattr(F, "workspace_env", lambda: ("proj.fake_cdr", "billing"))
    monkeypatch.setattr(F, "load_mondo", lambda args: (edges, nodes))
    monkeypatch.setattr(F, "load_dismech", lambda args: (w.disorders, {}))
    monkeypatch.setattr(F, "load_sssom", lambda args: (empty, empty, hpo_sssom))
    monkeypatch.setattr(F.sssom, "ladder_links", lambda m, c, h: w.links)
    monkeypatch.setattr(F, "load_hpo", lambda args: (w.hpo_labels, w.hpo_parents))
    monkeypatch.setattr(F, "make_runner", fake_runner)
    with pytest.raises(RuntimeError, match="twentyq yield.*--max-request-mb"):
        F.main(["--out-dir", str(tmp_path / "out"), "--max-request-mb", "0.001"])
    assert labels == ["twentyq hpo_desc"]       # vocabulary only; no CDR person query ran
