"""Twenty Questions feasibility audit: pure lookup sets (no BigQuery).

Label sets (which concepts mean "has disease D"), ancestor sets (broader Mondo codes a
person may carry) and phenotype concept sets (what a question about HPO term X can see),
all keyed by `d_idx` = position of the disease in `d_ids` (the sorted DisMech list).
Task 5 packs these into INT64 arrays for BigQuery.
"""
from __future__ import annotations

from collections import deque

import pandas as pd

from rapidaudit.dismech import FREQUENT_BINS, Disorder
from rapidaudit.hpo import descendants as hpo_descendants
from rapidaudit.mondo_to_omop_mapping import _descendants as _mondo_descendants

ROOT = "MONDO:0000001"


def mondo_depths(child_adj: dict, root: str = ROOT) -> dict[str, int]:
    """Shortest is_a distance from `root` (BFS over parent -> children)."""
    depth = {root: 0}
    q = deque([root])
    while q:
        n = q.popleft()
        for c in child_adj.get(n, ()):
            if c not in depth:
                depth[c] = depth[n] + 1
                q.append(c)
    return depth


def label_targets(d_ids: list[str], child_adj: dict, label_ids: set[str]) -> pd.DataFrame:
    """For disease `d_ids[i]`: every Mondo id in {D} ∪ descendants(D) that occurs in the links."""
    rows = []
    for i, d in enumerate(d_ids):
        for m in sorted(({d} | _mondo_descendants(child_adj, d)) & label_ids):
            rows.append((m, i))
    return pd.DataFrame(rows, columns=["mondo_id", "d_idx"]).astype({"d_idx": "int64"})


def ancestor_targets(d_ids: list[str], child_adj: dict, label_ids: set[str],
                     depths: dict[str, int], top_depth: int = 2) -> pd.DataFrame:
    """Strict Mondo ancestors of each disease that occur in the links, with the shortest
    distance; ancestors with `depths[a] <= top_depth` (category-level) are excluded."""
    parents: dict[str, list[str]] = {}
    for p, cs in child_adj.items():
        for c in cs:
            parents.setdefault(c, []).append(p)
    rows = []
    for i, d in enumerate(d_ids):
        dist = {d: 0}
        q = deque([d])
        while q:
            n = q.popleft()
            for p in parents.get(n, ()):
                if p not in dist:
                    dist[p] = dist[n] + 1
                    q.append(p)
        for a, k in sorted(dist.items()):
            if a != d and a in label_ids and depths.get(a, 0) > top_depth:
                rows.append((a, i, k))
    return pd.DataFrame(rows, columns=["mondo_id", "d_idx", "dist"]).astype(
        {"d_idx": "int64", "dist": "int64"})


def label_std_concepts(links: pd.DataFrame, targets: pd.DataFrame) -> dict[int, set[int]]:
    """d_idx -> standard concept ids (link steps 2 and 4; step 1 is keyed on source
    concepts) whose Mondo label is in D's closure."""
    std = links[links["step"].isin([2, 4])]
    merged = targets.merge(std, on="mondo_id")
    out: dict[int, set[int]] = {int(i): set() for i in targets["d_idx"].unique()}
    for i, c in zip(merged["d_idx"], merged["concept_id"]):
        out[int(i)].add(int(c))
    return out


def phenotype_table(disorders: list[Disorder], hpo_children: dict, hpo_known: set[str],
                    hrows: pd.DataFrame, omop_desc: pd.DataFrame,
                    label_std: dict[int, set[int]]) -> pd.DataFrame:
    """One row per (d_idx, phenotype). Concepts of X = OMOP descendants of every concept
    mapped to X or an HPO descendant of X, minus the disease's label concepts.
    `unmapped` reason precedence: no_hp_id, hp_unknown, no_omop (no concepts before the
    label subtraction), only_label_codes (none left after), else None.
    `flag_only`: askable and every contributing mapped concept (one leaving >= 1 concept
    after the subtraction) comes only from `ladder_resolution == "mondo"` rows."""
    desc: dict[int, set[int]] = {}
    for c, d in zip(omop_desc["concept_id"], omop_desc["descendant_id"]):
        desc.setdefault(int(c), set()).add(int(d))
    by_hp: dict[str, dict[int, bool]] = {}   # hp_id -> {concept: has an 'hpo' row}
    for c, h, r in zip(hrows["concept_id"], hrows["hp_id"], hrows["ladder_resolution"]):
        cur = by_hp.setdefault(h, {})
        cur[int(c)] = cur.get(int(c), False) or r == "hpo"
    rows = []
    for i, d in enumerate(disorders):
        lab = label_std.get(i, set())
        for p in d.phenotypes:
            mapped: dict[int, bool] = {}
            n, reason, flag_only = 0, None, False
            if p.hp_id is None:
                reason = "no_hp_id"
            elif p.hp_id not in hpo_known:
                reason = "hp_unknown"
            else:
                for h in hpo_descendants(hpo_children, p.hp_id):
                    for c, is_hpo in by_hp.get(h, {}).items():
                        mapped[c] = mapped.get(c, False) or is_hpo
                before = set().union(*(desc.get(c, set()) for c in mapped)) if mapped else set()
                after = before - lab
                n = len(after)
                if not before:
                    reason = "no_omop"
                elif not after:
                    reason = "only_label_codes"
                else:
                    contrib = [c for c in mapped if desc.get(c, set()) - lab]
                    flag_only = not any(mapped[c] for c in contrib)
            rows.append((i, p.hp_id, p.name, p.frequency, p.frequency in FREQUENT_BINS,
                         p.diagnostic, n, reason is None, flag_only, reason))
    df = pd.DataFrame(rows, columns=[
        "d_idx", "hp_id", "name", "frequency", "frequent", "diagnostic", "n_concepts",
        "askable", "flag_only", "unmapped"]).astype({"d_idx": "int64", "n_concepts": "int64"})
    df["unmapped"] = pd.Series([r[-1] for r in rows], dtype=object, index=df.index)  # keep None
    return df


def y_tags(hrows: pd.DataFrame, omop_desc: pd.DataFrame) -> tuple[pd.DataFrame, list[str]]:
    """Frame `concept_id, y_idx` (a concept the HPO SSSOM maps DIRECTLY to an HP term ->
    that term's index) and the sorted y index list (HP ids with >= 1 mapped concept present
    in `omop_desc`, i.e. with a standard Condition concept at or below it). The queries
    expand the mapped concepts through `concept_ancestor` as `HPO_DESC_SQL` does, so the
    descendant-expanded map (several times larger) never travels as a parameter. Label
    codes are NOT subtracted here: they are by definition after the cutoff for new cases
    and absent for background persons."""
    d = hrows[hrows["concept_id"].isin(set(omop_desc["concept_id"]))]
    y_index = sorted(d["hp_id"].unique())
    pos = {h: i for i, h in enumerate(y_index)}
    tags = d[["concept_id", "hp_id"]].drop_duplicates()
    out = pd.DataFrame({"concept_id": tags["concept_id"].astype("int64").values,
                        "y_idx": tags["hp_id"].map(pos).astype("int64").values})
    return out.sort_values(["concept_id", "y_idx"]).reset_index(drop=True), y_index


def dx_xy(ptable: pd.DataFrame, hpo_children: dict,
          y_index: list[str]) -> tuple[pd.DataFrame, pd.DataFrame, list[str]]:
    """Frames `d_idx, x_idx` (X is an askable phenotype of D) and `x_idx, y_idx` (Y in
    ({X} ∪ HPO-descendants(X)) ∩ y_index), plus the sorted distinct askable HP ids. A
    phenotype's Y set depends only on X, so the (D, X, Y) triples are exactly the join of
    the two on `x_idx`; shipping the factors keeps the query parameters small."""
    ask = ptable[ptable["askable"]]
    x_index = sorted(ask["hp_id"].unique())
    xpos = {h: i for i, h in enumerate(x_index)}
    ypos = {h: i for i, h in enumerate(y_index)}
    dx = sorted({(int(i), xpos[h]) for i, h in zip(ask["d_idx"], ask["hp_id"])})
    xy = sorted({(xpos[h], ypos[y]) for h in x_index
                 for y in hpo_descendants(hpo_children, h) if y in ypos})
    return (pd.DataFrame(dx, columns=["d_idx", "x_idx"]).astype("int64"),
            pd.DataFrame(xy, columns=["x_idx", "y_idx"]).astype("int64"), x_index)


def nested_in(d_ids: list[str], child_adj: dict) -> list[str]:
    """Per disease (in `d_ids` order): the semicolon-joined sorted Mondo ids of the OTHER
    diseases in `d_ids` whose Mondo closure contains it. Their label sets include this
    disease's, so their counts include its cases: publishing a parent's count next to a
    child's lets a reader subtract."""
    ids = set(d_ids)
    inside: dict[str, list[str]] = {d: [] for d in d_ids}
    for p in sorted(ids):
        for c in _mondo_descendants(child_adj, p) & ids:
            if c != p:
                inside[c].append(p)
    return [";".join(sorted(inside[d])) for d in d_ids]
