import pandas as pd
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
    # the directly mapped concepts only: the query expands them through concept_ancestor
    got = sorted(zip(tags.concept_id, tags.y_idx))
    assert got == [(100, 0), (200, 1), (900, 2)]


def test_y_tags_drop_concepts_without_standard_condition_descendants():
    w = world()
    hrows = pd.concat([w.hrows, pd.DataFrame({"concept_id": [5555], "hp_id": ["HP:0000031"],
                                              "ladder_resolution": ["hpo"]})])
    tags, y_index = ts.y_tags(hrows, w.omop_desc)
    assert "HP:0000031" not in y_index and 5555 not in set(tags.concept_id)


def test_dx_xy_factorise_the_triples():
    w = world()
    pt, kids = _ptable(w)
    _, y_index = ts.y_tags(w.hrows, w.omop_desc)
    dx, xy, x_index = ts.dx_xy(pt, kids, y_index)
    assert x_index == ["HP:0000010", "HP:0000020"]
    assert y_index.index("HP:0000011") == 0
    assert list(dx.columns) == ["d_idx", "x_idx"] and list(xy.columns) == ["x_idx", "y_idx"]
    assert set(map(tuple, dx.values.tolist())) == {(0, 0), (1, 0), (1, 1)}
    # X (x 0) sees Y (y 0) through the HPO hierarchy; Z (x 1) itself; Q is not askable
    assert set(map(tuple, xy.values.tolist())) == {(0, 0), (1, 1)}
    triples = dx.merge(xy, on="x_idx")
    assert set(map(tuple, triples[["d_idx", "x_idx", "y_idx"]].values.tolist())) == {
        (0, 0, 0), (1, 0, 0), (1, 1, 1)}


def test_nested_in_lists_dismech_ancestors():
    w = world()
    assert ts.nested_in(w.d_ids, w.child_adj) == ["", "MONDO:0000200"]   # NPC inside NP
    adj = {**w.child_adj, "MONDO:0000100": ["MONDO:0000200", "MONDO:0000400"],
           "MONDO:0000400": ["MONDO:0000300"]}
    ids = ["MONDO:0000100", "MONDO:0000200", "MONDO:0000300", "MONDO:0000999"]
    assert ts.nested_in(ids, adj) == ["", "MONDO:0000100", "MONDO:0000100;MONDO:0000200", ""]
