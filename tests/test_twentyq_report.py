import numpy as np
import pandas as pd

from audits import twentyq_report as R
from rapidaudit.dismech import Disorder

DOM = [f"{d}_{k}" for d in ("condition", "drug", "measurement", "procedure") for k in (1, 5, 20)]


def _disorders():
    return [Disorder("MONDO:0000200", "NP", "Lipid", ("a",), ()),
            Disorder("MONDO:0000300", "NPC", None, ("b",), ())]


def _ptable():
    cols = ["d_idx", "hp_id", "name", "frequency", "frequent", "diagnostic", "n_concepts",
            "askable", "flag_only", "unmapped"]
    rows = [(1, "HP:1", "a", "FREQUENT", True, True, 3, True, False, None),
            (1, "HP:2", "b", "OCCASIONAL", False, False, 2, True, True, None),
            (1, "HP:3", "c", "FREQUENT", True, False, 0, False, False, "no_omop")]
    return pd.DataFrame(rows, columns=cols)


def _yield(d, rule, **kw):
    r = dict(d_idx=d, rule=rule, cases=100, new=80, new_known=60, **{c: 0 for c in DOM})
    r.update(condition_1=50, condition_5=40, condition_20=30)
    r.update(kw)
    return r


def _inputs(yrows=None, sig=None, bg=None):
    yld = pd.DataFrame(yrows if yrows is not None else
                       [_yield(1, 1), _yield(1, 2, cases=90, new=70, new_known=55)])
    head = pd.DataFrame([(1, 1, "1", 40), (1, 1, "2", 10), (1, 1, "3+", 10)],
                        columns=["d_idx", "rule", "dist_bin", "n"])
    sig = pd.DataFrame(sig if sig is not None else
                       [(1, 1, 30, 25), (1, 2, 28, 22)],
                       columns=["d_idx", "rule", "n_x1", "n_x3"])
    bg = pd.DataFrame(bg if bg is not None else [(1, 100000, 20000, 5000)],
                      columns=["d_idx", "den", "n_x1", "n_x3"])
    return yld, head, sig, bg


def _table(**kw):
    yld, head, sig, bg = _inputs(**kw)
    return R.disease_table(_disorders(), _ptable(), yld, head, sig, bg,
                           {"MONDO:0000200": False, "MONDO:0000300": True})


def test_missing_disease_gets_zero_row():
    t = _table()
    assert len(t) == 4 and set(t["rule"]) == {1, 2}
    z = t[(t.mondo_id == "MONDO:0000200") & (t.rule == 1)].iloc[0]
    assert z.new_known == 0 and z.head_1 == 0 and z.sig_x1 == 0 and z.n_pheno == 0
    r = t[(t.mondo_id == "MONDO:0000300") & (t.rule == 1)].iloc[0]
    assert (r.n_pheno, r.n_askable, r.n_askable_frequent, r.n_askable_diagnostic,
            r.n_flag_only, r.n_unmapped) == (3, 2, 1, 1, 1, 1)
    assert (r.head_1, r.head_2, r.head_3plus) == (40, 10, 10)
    assert r.bg_den == 100000 and r.bg_x1 == 20000 and r.rare
    r2 = t[(t.mondo_id == "MONDO:0000300") & (t.rule == 2)].iloc[0]
    assert r2.head_1 == 0 and r2.sig_x1 == 28


def test_rates_only_when_all_inputs_ge_20():
    lo = R.add_rates(_table(sig=[(1, 1, 19, 25), (1, 2, 28, 22)],
                            yrows=[_yield(1, 1, new_known=25), _yield(1, 2)]))
    a = lo[(lo.mondo_id == "MONDO:0000300") & (lo.rule == 1)].iloc[0]
    assert np.isnan(a.sig_rate1) and np.isnan(a.lift1)
    assert a.sig_rate3 == 1.0 and a.bg_rate1 == 0.2
    ok = R.add_rates(_table(sig=[(1, 1, 25, 22), (1, 2, 28, 22)],
                            yrows=[_yield(1, 1, new_known=30), _yield(1, 2)]))
    b = ok[(ok.mondo_id == "MONDO:0000300") & (ok.rule == 1)].iloc[0]
    assert b.sig_rate1 == round(25 / 30, 3) and b.lift1 == round((25 / 30) / 0.2, 2)
    z = ok[ok.mondo_id == "MONDO:0000200"].iloc[0]
    assert np.isnan(z.sig_rate1) and np.isnan(z.bg_rate1)


def _cells_ok(df, skip=()):
    for c in df.columns:
        if c in skip or df[c].dtype != object:
            continue
        for v in df[c]:
            if isinstance(v, str) and (v[:1].isdigit() or v.startswith("<")):
                n = int(v.replace(",", "")) if v[0].isdigit() else None
                assert v == "0" or v == "<20" or n >= 20, (c, v)


def test_masked_has_no_small_counts_or_bg():
    t = R.add_rates(_table(
        yrows=[_yield(1, 1, condition_20=7, drug_1=1, new=19), _yield(1, 2)],
        sig=[(1, 1, 5, 3), (1, 2, 28, 22)]))
    m = R.masked(t)
    assert not {"bg_den", "bg_x1", "bg_x3"} & set(m.columns)
    for c in ("new", "condition_20", "drug_1", "sig_x1", "head_1"):
        assert m[c].map(lambda v: v == "0" or v == "<20" or int(v.replace(",", "")) >= 20).all()
    assert (m["new"] == "<20").any() and (m["condition_20"] == "<20").any()
    _cells_ok(m, skip=("mondo_id", "name", "category"))


def test_pooled_is_disease_counts_only():
    t = R.add_rates(_table(yrows=[_yield(1, 1), _yield(1, 2, new_known=10, condition_5=5)],
                           sig=[(1, 1, 30, 25), (1, 2, 30, 25)]))
    p = R.pooled(t)
    assert set(p.columns) == {"category", "rare", "rule", "n_diseases", "n_new_known_20",
                              "n_rich_20", "n_askable_frequent_3", "n_shortlisted"}
    assert len(p) == 4 and (p["n_diseases"] == 1).all()
    npc = p[p.rare]
    npc1 = npc[npc.rule == 1].iloc[0]
    # NPC has 1 askable frequent phenotype -> fails n_askable_frequent_3, so not shortlisted
    assert (npc1.n_new_known_20, npc1.n_rich_20, npc1.n_askable_frequent_3,
            npc1.n_shortlisted) == (1, 1, 0, 0)
    npc2 = npc[npc.rule == 2].iloc[0]
    assert (npc2.n_new_known_20, npc2.n_rich_20) == (0, 0)
    assert p[~p.rare]["n_new_known_20"].sum() == 0


def test_n_unmapped_excludes_flag_only():
    r = _table().query("mondo_id == 'MONDO:0000300' and rule == 1").iloc[0]
    assert r.n_flag_only == 1 and r.n_unmapped == 1  # flag-only row is askable


def test_shortlist_filters_and_orders():
    t = R.add_rates(_table())
    rows = []
    for i, (nk, c5, fr, x1) in enumerate([(60, 40, 3, 30), (60, 10, 3, 40), (60, 40, 1, 40),
                                          (60, 50, 3, 40)]):
        rows.append(dict(mondo_id=f"M{i}", name=f"n{i}", category="c", rare=True, rule=1,
                         n_askable_frequent=fr, new_known=nk, condition_5=c5, sig_x1=x1,
                         bg_x1=20000, bg_den=100000))
    big = pd.DataFrame(rows)
    big = R.add_rates(big.assign(sig_x3=25, bg_x3=5000, head_1=0))
    s = R.shortlist(big, 1)
    # M1 fails richness, M2 fails askable_frequent; M3 (lift higher) before M0
    assert list(s["mondo_id"]) == ["M3", "M0"]
    assert R.shortlist(t, 2).empty
    assert not {"bg_den", "bg_x1", "bg_x3"} & set(s.columns)


def test_report_mentions_sample_and_pins():
    t = R.add_rates(_table())
    s = R.shortlist(t, 1)
    meta = {"sample_pct": 5, "cutoff": "2023-10-01", "pins": {"DisMech": "abc123"}}
    txt = R.format_report(t, R.pooled(t), s, meta)
    assert "sample" in txt and "abc123" in txt and "2023-10-01" in txt
    assert "Shortlist" not in txt
    assert "about 100,000" in txt
    assert "withheld" in txt and "bg_den" not in txt and "bg_x1" not in txt
    assert "numerators are withheld" in txt
    full = R.format_report(t, R.pooled(t), s, {**meta, "sample_pct": None})
    assert "Shortlist" in full and "sample" not in full.lower().split("nested")[0]


def test_report_has_no_bg_den_value_or_small_counts():
    t = R.add_rates(_table(bg=[(1, 99000, 20000, 5000)],
                           yrows=[_yield(1, 1, new=19), _yield(1, 2)]))
    txt = R.format_report(t, R.pooled(t), R.shortlist(t, 1), {"cutoff": "x"})
    assert "99,000" in txt  # the one header denominator (rounded)
    assert "99000" not in txt and "bg_den" not in txt
    assert "| 19 |" not in txt


def test_mapping_tsv_no_person_counts():
    m = R.mapping_tsv(_ptable(), _disorders())
    assert set(m.columns) >= {"mondo_id", "disease", "hp_id", "frequency", "askable",
                              "n_concepts"}
    assert len(m) == 3 and (m["mondo_id"] == "MONDO:0000300").all()
