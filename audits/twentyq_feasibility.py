"""Twenty Questions feasibility audit driver (Workbench; BigQuery).

Counts, per DisMech disease, how many people have a first diagnosis on or after a cutoff
and enough record before it to play against; how much of the disease's phenotype list
maps to OMOP; and how often a phenotype question's answer is already in the record
before the cutoff (signal) versus in background persons. Only masked counts leave.

Order: inputs -> Mondo / HPO / links -> HPO_DESC_SQL (vocabulary) -> phenotype, y-tag,
(disease, X) and (X, Y) sets -> packed lookups -> request-size pre-flight (every job
built and sized before any is sent) -> the four aggregate queries -> report.
Design: docs/superpowers/specs/2026-12-29-twentyq-feasibility-design.md.
"""
from __future__ import annotations

import argparse
import datetime as dt
import json
import sys
from pathlib import Path

import pandas as pd

from audits import twentyq_report as rep
from audits import twentyq_sets as ts
from audits import twentyq_sql as sq
from rapidaudit import aou_mondo_sssom as sssom
from rapidaudit.aou import bq_client, download_cached, workspace_env
from rapidaudit.dismech import DISMECH_COMMIT, fetch_disorders, load_disorders
from rapidaudit.hpo import HPO_VERSION, children_of, fetch_hpo_obo, parse_hpo_dag
from rapidaudit.mondo_to_omop_mapping import (_disease_child_adjacency, _disease_nodes,
                                              _subsets_table)

RARE_FLAGS = ("orphanet_rare", "gard_rare", "nord_rare")


def run_name(after: str, sample_pct) -> str:
    return f"twentyq_{after}" + (f"_sample{int(sample_pct)}" if sample_pct else "")


def effective_bg_sample(sample_pct, bg_sample_pct):
    """The background sample actually in force: both filters hash the same person id, so
    the smaller one nests inside the larger and wins."""
    vals = [int(v) for v in (sample_pct, bg_sample_pct) if v]
    return min(vals) if vals else None


# ---- loaders: module-level so the end-to-end test can replace them --------------------

def load_mondo(args) -> tuple[pd.DataFrame, pd.DataFrame]:
    cache = Path(args.cache_dir) / "mondo"
    edges = pd.read_csv(download_cached(args.mondo_version, "mondo_edges.tsv", cache),
                        sep="\t", dtype=str)
    nodes = pd.read_csv(download_cached(args.mondo_version, "mondo_nodes.tsv", cache),
                        sep="\t", dtype=str)
    return edges, nodes


def load_dismech(args):
    paths = fetch_disorders(args.dismech_commit, Path(args.cache_dir))
    return load_disorders(paths)


def load_sssom(args) -> tuple[pd.DataFrame, pd.DataFrame, pd.DataFrame]:
    files = sssom.fetch_release(Path(args.cache_dir))
    return tuple(sssom.read_sssom(files[n]) for n in (
        "aou_mondo.sssom.tsv", "aou_mondo_climb.sssom.tsv", "aou_mondo_hpo.sssom.tsv"))


def load_hpo(args) -> tuple[dict, dict]:
    path = fetch_hpo_obo(args.hpo_version, Path(args.cache_dir))
    return parse_hpo_dag(Path(path).read_text(encoding="utf-8"))


def make_runner(args, cdr: str, stats: dict) -> sq.Runner:
    billing = workspace_env()[1]
    return sq.bigquery_runner(bq_client(billing), cdr, sample_pct=args.sample_pct,
                              bg_sample_pct=args.bg_sample_pct, max_gb=args.max_gb,
                              timeout_min=args.timeout_min, stats=stats,
                              max_request_mb=args.max_request_mb)


# ---- driver --------------------------------------------------------------------------

def _parser() -> argparse.ArgumentParser:
    p = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    p.add_argument("--out-dir", required=True)
    p.add_argument("--after", default="2023-10-01",
                   help="cutoff date: 'before' is strictly earlier; new cases start on/after")
    p.add_argument("--dismech-commit", default=DISMECH_COMMIT)
    p.add_argument("--mondo-version", default="2026-06-02")
    p.add_argument("--hpo-version", default=HPO_VERSION)
    p.add_argument("--cache-dir", default="data")
    p.add_argument("--top-depth", type=int, default=2,
                   help="Mondo ancestors at this depth or shallower are not head-start codes")
    p.add_argument("--bg-sample-pct", type=int, default=10,
                   help="percent of persons in the background queries")
    p.add_argument("--sample-pct", type=int, default=None,
                   help="trial: percent of persons in ALL queries (bytes billed do not drop)")
    p.add_argument("--max-gb", type=float, default=200)
    p.add_argument("--timeout-min", type=float, default=30)
    p.add_argument("--max-request-mb", type=float, default=9,
                   help="refuse a job whose request (query text + packed lookups, as the "
                        "client serialises them) is over this; BigQuery's limit is 10 MB")
    p.add_argument("--shortlist-rule", type=int, choices=rep.RULES, default=2)
    p.add_argument("--min-rich", type=int, default=20,
                   help="shortlist: new cases with >= 5 condition concepts before the cutoff")
    p.add_argument("--min-askable-frequent", type=int, default=3)
    return p


def _say(msg: str) -> None:
    sys.stderr.write(f"[twentyq] {msg}\n")
    sys.stderr.flush()


def main(argv=None) -> int:
    args = _parser().parse_args(argv)
    cutoff = dt.date.fromisoformat(args.after)
    cdr, _ = workspace_env()
    out = Path(args.out_dir) / cdr.split(".")[-1]
    out.mkdir(parents=True, exist_ok=True)
    stats: dict = {}

    # inputs
    disorders, skips = load_dismech(args)
    edges, nodes = load_mondo(args)
    hpo_labels, hpo_parents = load_hpo(args)
    main_s, climb_s, hpo_s = load_sssom(args)
    links = sssom.ladder_links(main_s, climb_s, hpo_s)
    hrows = sssom.hpo_rows(hpo_s)
    hpo_kids = children_of(hpo_parents)

    # Mondo sets
    d_ids = [d.mondo_id for d in disorders]
    child_adj = _disease_child_adjacency(edges, nodes)
    depths = ts.mondo_depths(child_adj)
    label_ids = set(links["mondo_id"])
    lt = ts.label_targets(d_ids, child_adj, label_ids)
    at = ts.ancestor_targets(d_ids, child_adj, label_ids, depths, args.top_depth)
    label_std = ts.label_std_concepts(links, lt)
    dn = _disease_nodes(nodes, child_adj)
    subs = _subsets_table(dn.assign(subsets=dn["subsets"].fillna("")))
    rare = {m: bool(r) for m, r in zip(subs["id"], subs[list(RARE_FLAGS)].any(axis=1))}
    n_rare_unknown = sum(d not in rare for d in d_ids)   # not a Mondo disease node
    nested = ts.nested_in(d_ids, child_adj)

    run = make_runner(args, cdr, stats)

    # vocabulary: OMOP descendants of the HPO-mapped concepts (needed by the phenotype sets)
    _say("HPO descendant concepts (vocabulary query)")
    omop_desc = run(sq.HPO_DESC_SQL, sq.hpoc_lookup(hrows["concept_id"]), {},
                    "twentyq hpo_desc")

    ptable = ts.phenotype_table(disorders, hpo_kids, set(hpo_labels), hrows, omop_desc,
                                label_std)
    yt, y_index = ts.y_tags(hrows, omop_desc)
    dx, xy, _x_index = ts.dx_xy(ptable, hpo_kids, y_index)
    lookups = sq.query_lookups(links, lt, at, yt, dx, xy)

    sizes = {name: int(len(frame)) for name, (frame, _spec) in lookups.items()}
    sizes["total"] = sum(sizes.values())
    for name, n in sizes.items():
        _say(f"lookup {name}: {n:,} values")

    # pre-flight: every job's request sized before any of them is sent
    req = sq.request_sizes(lookups, cutoff, cdr=cdr, sample_pct=args.sample_pct,
                           bg_sample_pct=args.bg_sample_pct)
    for job, sz in req.items():
        _say(f"request {job}: {sz['total'] / 1e6:.2f} MB ("
             + ", ".join(f"{k} {v / 1e6:.2f}" for k, v in sz.items() if k != "total") + ")")
    sq.check_request_sizes(req, args.max_request_mb)

    res = sq.run_queries(run, lookups, cutoff)

    table = rep.disease_table(disorders, ptable, res["yield"], res["head"], res["signal"],
                              res["bg"], rare, nested)
    rated = rep.add_rates(table)
    short = rep.shortlist(rated, args.shortlist_rule, args.min_rich, "condition_5",
                          args.min_askable_frequent)
    pooled = rep.pooled(rated, args.min_rich, args.min_askable_frequent, "condition_5",
                        sample=bool(args.sample_pct))
    pins = {"dismech_commit": args.dismech_commit, "aou_on_mondo_release": sssom.RELEASE,
            "hpo_version": args.hpo_version, "mondo_version": args.mondo_version}
    meta = {"cutoff": args.after, "pins": pins, "sample_pct": args.sample_pct,
            "dataset": cdr.split(".")[-1], "skips": skips}
    name = run_name(args.after, args.sample_pct)

    (out / f"{name}_report.md").write_text(rep.format_report(rated, pooled,
                                                              short, meta))
    rep.masked(rated).to_csv(out / f"{name}_table.tsv", sep="\t", index=False)
    pooled.to_csv(out / f"{name}_pooled.tsv", sep="\t", index=False,
                  na_rep="unknown")   # disease counts; NA = rarity unknown
    rep.mapping_tsv(ptable, disorders).to_csv(out / f"{name}_mapping.tsv", sep="\t",
                                              index=False)
    (out / f"{name}_run.json").write_text(json.dumps({
        "args": vars(args), "pins": pins, "sssom_sha256": sssom.FILES,
        "skips": skips, "n_rare_unknown": n_rare_unknown,
        "lookup_sizes": sizes, "request_bytes": req,
        "effective_bg_sample_pct": effective_bg_sample(args.sample_pct, args.bg_sample_pct),
        "gb_billed": stats.get("gb_billed", 0.0), "slot_hours": stats.get("slot_hours", 0.0),
        "n_diseases": len(disorders)}, indent=1, default=str))
    _say(f"wrote {out / name}_*  ({stats.get('gb_billed', 0.0):.1f} GB billed, "
         f"{stats.get('slot_hours', 0.0):.2f} slot-hours)")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
