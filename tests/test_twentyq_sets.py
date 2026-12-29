from rapidaudit.hpo import children_of
from tests.twentyq_world import world

from audits import twentyq_sets as ts


def _targets(w):
    return ts.label_targets(w.d_ids, w.child_adj, w.label_ids)


def _ptable(w):
    t = _targets(w)
    ls = ts.label_std_concepts(w.links, t)
    kids = children_of(w.hpo_parents)
    return ts.phenotype_table(w.disorders, kids, set(w.hpo_labels), w.hrows, w.omop_desc, ls), kids


def test_mondo_depths():
    w = world()
    d = ts.mondo_depths(w.child_adj)
    assert d["MONDO:0000300"] == 4 and d["MONDO:0000001"] == 0 and d["MONDO:0000100"] == 2


def test_label_targets_include_descendants():
    w = world()
    t = _targets(w)
    got = {i: set(g.mondo_id) for i, g in t.groupby("d_idx")}
    assert got[0] == {"MONDO:0000200", "MONDO:0000300"}   # NP
    assert got[1] == {"MONDO:0000300"}                    # NPC


def test_ancestor_targets_skip_top_levels():
    w = world()
    depths = ts.mondo_depths(w.child_adj)
    a = ts.ancestor_targets(w.d_ids, w.child_adj, w.label_ids, depths)
    assert [(r.mondo_id, r.d_idx, r.dist) for r in a.itertuples() if r.d_idx == 1] == [
        ("MONDO:0000200", 1, 1)]
    a1 = ts.ancestor_targets(w.d_ids, w.child_adj, w.label_ids, depths, top_depth=1)
    assert sorted((r.mondo_id, r.dist) for r in a1.itertuples() if r.d_idx == 1) == [
        ("MONDO:0000100", 2), ("MONDO:0000200", 1)]


def test_label_std_concepts_steps_2_and_4_only():
    w = world()
    ls = ts.label_std_concepts(w.links, _targets(w))
    assert ls[1] == {900}          # 555 is a step-1 source concept
    assert ls[0] == {800, 900}


def test_phenotype_table_reasons_and_counts():
    w = world()
    pt, _ = _ptable(w)
    r = pt[pt.d_idx == 1].set_index("name")
    x = r.loc["X"]
    assert x.n_concepts == 2 and x.frequent and x.askable and x.unmapped is None
    assert not x.flag_only and not x.diagnostic
    q = r.loc["Q"]
    assert q.unmapped == "only_label_codes" and not q.askable and q.n_concepts == 0
    assert r.loc["Gone"].unmapped == "hp_unknown" and not r.loc["Gone"].askable
    assert r.loc["No id"].unmapped == "no_hp_id"
    z = r.loc["Z"]
    assert z.askable and z.flag_only and not z.frequent
    assert r.loc["Q"].diagnostic
    # for NP, label closure includes NPC's concept, but Q is not an NP phenotype
    assert len(pt[pt.d_idx == 0]) == 1


def test_y_tags_and_index():
    w = world()
    tags, y_index = ts.y_tags(w.hrows, w.omop_desc)
    assert y_index == ["HP:0000011", "HP:0000020", "HP:0000030"]
    got = sorted(zip(tags.concept_id, tags.y_idx))
    assert got == [(100, 0), (101, 0), (200, 1), (900, 2)]


def test_dxy_triples_expand_hpo_descendants():
    w = world()
    pt, kids = _ptable(w)
    _, y_index = ts.y_tags(w.hrows, w.omop_desc)
    tr, x_index = ts.dxy_triples(pt, kids, y_index)
    assert x_index == ["HP:0000010", "HP:0000020"]
    assert y_index.index("HP:0000011") == 0
    got = set(map(tuple, tr[["d_idx", "x_idx", "y_idx"]].values.tolist()))
    assert (1, 0, 0) in got and (1, 1, 1) in got and (0, 0, 0) in got
    assert not any(t[1] == 2 for t in got)
