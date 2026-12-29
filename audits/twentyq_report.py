"""Twenty Questions feasibility: disease table, rates, shortlist, pooled rows, report.

Pure pandas. Egress rules (CLAUDE.md, controller ruling E1): every count passes through
`rapidaudit.egress.mask_counts`; a rate is published only where every count behind it is
>= 20; per-disease background denominators (`bg_den`) are never published, because
`bg_den` = background total minus the disease's background cases and so reveals small case
counts by subtraction. The report states one denominator, rounded.
"""
from __future__ import annotations

import numpy as np
import pandas as pd

from rapidaudit.dismech import Disorder
from rapidaudit.egress import EGRESS_FLOOR, mask_counts

RULES = (1, 2)
DOMAINS = ("condition", "drug", "measurement", "procedure")
YIELD_COLS = ["cases", "new", "new_known"] + [f"{d}_{k}" for d in DOMAINS for k in (1, 5, 20)]
COVER_COLS = ["n_pheno", "n_askable", "n_askable_frequent", "n_askable_diagnostic",
              "n_flag_only", "n_unmapped"]
HEAD_COLS = ["head_1", "head_2", "head_3plus"]
SIG_COLS = ["sig_x1", "sig_x3"]
BG_COLS = ["bg_den", "bg_x1", "bg_x3"]
WITHHELD = ["bg_den", "bg_x1", "bg_x3"]   # raw-frame only; used for rates, never published
IDENTITY = ["mondo_id", "name", "category", "rare", "rule"]
RATE_COLS = ["sig_rate1", "sig_rate3", "bg_rate1", "bg_rate3", "lift1"]
COUNT_COLS = COVER_COLS + YIELD_COLS + HEAD_COLS + SIG_COLS + BG_COLS
_BIN = {"1": "head_1", "2": "head_2", "3+": "head_3plus"}


def disease_table(disorders: list[Disorder], ptable: pd.DataFrame, yld: pd.DataFrame,
                  head: pd.DataFrame, sig: pd.DataFrame, bg: pd.DataFrame,
                  rare: dict[str, bool]) -> pd.DataFrame:
    """One row per (disease, rule); diseases with no query rows get zeros.
    `n_unmapped` counts phenotype rows whose `unmapped` reason is not None; flag-only rows
    are askable, so they are not counted there."""
    base = pd.DataFrame([(i, r) for i in range(len(disorders)) for r in RULES],
                        columns=["d_idx", "rule"]).astype("int64")
    ident = pd.DataFrame([(i, d.mondo_id, d.name, d.category, bool(rare.get(d.mondo_id, False)))
                          for i, d in enumerate(disorders)],
                         columns=["d_idx", "mondo_id", "name", "category", "rare"])
    p = ptable.assign(
        n_pheno=1, n_askable=ptable["askable"].astype(int),
        n_askable_frequent=(ptable["askable"] & ptable["frequent"]).astype(int),
        n_askable_diagnostic=(ptable["askable"] & ptable["diagnostic"]).astype(int),
        n_flag_only=ptable["flag_only"].astype(int),
        n_unmapped=ptable["unmapped"].notna().astype(int))
    cover = p.groupby("d_idx")[COVER_COLS].sum().reset_index()
    h = head.assign(col=head["dist_bin"].astype(str).map(_BIN)).pivot_table(
        index=["d_idx", "rule"], columns="col", values="n", aggfunc="sum").reset_index()
    sg = sig.rename(columns={"n_x1": "sig_x1", "n_x3": "sig_x3"})
    bgr = bg.rename(columns={"den": "bg_den", "n_x1": "bg_x1", "n_x3": "bg_x3"})
    t = base.merge(ident, on="d_idx", how="left").merge(cover, on="d_idx", how="left")
    t = t.merge(yld[["d_idx", "rule"] + YIELD_COLS], on=["d_idx", "rule"], how="left")
    t = t.merge(h, on=["d_idx", "rule"], how="left")
    t = t.merge(sg[["d_idx", "rule"] + SIG_COLS], on=["d_idx", "rule"], how="left")
    t = t.merge(bgr[["d_idx"] + BG_COLS], on="d_idx", how="left")
    for c in COUNT_COLS:
        if c not in t:
            t[c] = 0
        t[c] = t[c].fillna(0).astype("int64")
    return t[["d_idx"] + IDENTITY + COUNT_COLS].sort_values(["d_idx", "rule"]).reset_index(drop=True)


def _rate(num: pd.Series, den: pd.Series, digits: int, *guards: pd.Series) -> pd.Series:
    ok = (num >= EGRESS_FLOOR) & (den >= EGRESS_FLOOR)
    for g in guards:
        ok &= g >= EGRESS_FLOOR
    with np.errstate(divide="ignore", invalid="ignore"):
        r = (num / den).where(ok)
    return r.round(digits)


def add_rates(t: pd.DataFrame) -> pd.DataFrame:
    """Rates and lift, each NaN unless every count behind it is >= 20. Rounded for
    publication (3 decimals; lift 2), lift computed from the unrounded rates."""
    out = t.copy()
    s1 = _rate(t["sig_x1"], t["new_known"], 12)
    b1 = _rate(t["bg_x1"], t["bg_den"], 12)
    out["sig_rate1"] = s1.round(3)
    out["sig_rate3"] = _rate(t["sig_x3"], t["new_known"], 3)
    out["bg_rate1"] = b1.round(3)
    out["bg_rate3"] = _rate(t["bg_x3"], t["bg_den"], 3)
    out["lift1"] = (s1 / b1).round(2)
    return out


def shortlist(t: pd.DataFrame, rule: int, min_rich: int = 20, rich_col: str = "condition_5",
              min_askable_frequent: int = 3) -> pd.DataFrame:
    """Diseases passing all four checks under `rule`, best lift then richness first."""
    s = t[(t["rule"] == rule) & (t[rich_col] >= min_rich)
          & (t["n_askable_frequent"] >= min_askable_frequent)
          & (t["new_known"] >= EGRESS_FLOOR) & t["lift1"].notna()]
    s = s.sort_values(["lift1", rich_col], ascending=False).reset_index(drop=True)
    return s.drop(columns=WITHHELD, errors="ignore")  # background counts stay out of output


def pooled(t: pd.DataFrame) -> pd.DataFrame:
    """Counts of DISEASES (not participants) by (category, rare, rule): n_diseases,
    n_new_known_20, n_rich_20 (condition_5 >= 20), n_askable_frequent_3 and n_shortlisted
    (passes `shortlist` defaults). `t` must have rates (`add_rates`). Person counts are
    deliberately not pooled: pooled cells minus the published per-disease rows would reveal
    small counts. Disease counts are not participant counts, so they are not masked."""
    sl = {r: set(shortlist(t, r)["mondo_id"]) for r in RULES}
    g = pd.DataFrame({
        "category": t["category"].fillna("(none)"), "rare": t["rare"], "rule": t["rule"],
        "n_diseases": 1,
        "n_new_known_20": (t["new_known"] >= EGRESS_FLOOR).astype(int),
        "n_rich_20": (t["condition_5"] >= EGRESS_FLOOR).astype(int),
        "n_askable_frequent_3": (t["n_askable_frequent"] >= 3).astype(int),
        "n_shortlisted": [int(m in sl[r]) for m, r in zip(t["mondo_id"], t["rule"])]})
    return g.groupby(["category", "rare", "rule"], as_index=False).sum()


def mapping_tsv(ptable: pd.DataFrame, disorders: list[Disorder]) -> pd.DataFrame:
    """Per disease x phenotype, no person counts."""
    m = ptable.copy()
    m.insert(0, "mondo_id", [disorders[i].mondo_id for i in m["d_idx"]])
    m.insert(1, "disease", [disorders[i].name for i in m["d_idx"]])
    return m.drop(columns=["d_idx"]).reset_index(drop=True)


def masked(t: pd.DataFrame) -> pd.DataFrame:
    """Every count column through `mask_counts`; background counts dropped; rates kept.
    Columns already masked (strings) are left alone."""
    out = t.drop(columns=WITHHELD, errors="ignore")
    cols = [c for c in out.columns
            if c not in IDENTITY and c not in RATE_COLS and c != "d_idx"
            and pd.api.types.is_numeric_dtype(out[c])]
    return mask_counts(out.drop(columns=["d_idx"], errors="ignore"), cols)


def _md(df: pd.DataFrame) -> str:
    def f(v):
        if isinstance(v, float):
            return "–" if np.isnan(v) else f"{v:g}"
        return str(v)
    head = "| " + " | ".join(df.columns) + " |\n|" + "---|" * len(df.columns) + "\n"
    return head + "\n".join("| " + " | ".join(f(v) for v in r) + " |"
                            for r in df.itertuples(index=False)) + "\n"


def format_report(t: pd.DataFrame, pooled_t: pd.DataFrame, short: pd.DataFrame,
                  meta: dict) -> str:
    """Markdown report. Participant counts masked; background counts never printed except
    the single rounded denominator in the header. `pooled_t` holds disease counts only."""
    bg_total = int(round(t["bg_den"].max() / 1000.0)) * 1000 if len(t) else 0
    sample = meta.get("sample_pct")
    L = ["# Twenty Questions feasibility audit", ""]
    L.append(f"- Cutoff: {meta.get('cutoff')} (\"before\" is strictly earlier)")
    for k, v in (meta.get("pins") or {}).items():
        L.append(f"- {k}: {v}")
    if meta.get("dataset"):
        L.append(f"- CDR dataset: {meta['dataset']}")
    L.append(f"- Background (non-case persons with records before the cutoff): "
             f"about {bg_total:,}")
    if sample:
        L.append(f"- **These counts are from a {sample}% sample of persons**, not the full "
                 f"cohort; no shortlist is given.")
    L += ["", "## Skipped and unmapped", ""]
    r1 = t[t["rule"] == t["rule"].min()] if len(t) else t
    L.append(f"- Diseases: {len(r1)}; with no askable phenotype: "
             f"{int((r1['n_askable'] == 0).sum())}")
    L.append(f"- Phenotypes: {int(r1['n_pheno'].sum())}; askable "
             f"{int(r1['n_askable'].sum())}; flag-only {int(r1['n_flag_only'].sum())}; "
             f"unmapped {int(r1['n_unmapped'].sum())}")
    L += ["", "## Disease counts by category and rarity", "",
          "Counts of diseases (not participants).", "", _md(pooled_t), ""]
    if not sample:
        L += ["## Shortlist", ""]
        for rule in sorted(short["rule"].unique()) if len(short) else []:
            s = short[short["rule"] == rule]
            cols = ["mondo_id", "name", "rule", "new_known", "condition_5",
                    "n_askable_frequent", "head_1", "sig_rate1", "sig_rate3",
                    "bg_rate1", "lift1"]
            L += [f"Rule {rule}:", "", _md(masked(s)[cols]), ""]
        if not len(short):
            L += ["No disease passes all thresholds.", ""]
    L += ["## Notes", "",
          "- Nested columns: `cases ≥ new ≥ new_known ≥ condition_1 ≥ condition_5 ≥ "
          "condition_20`; head and signal counts are subsets of `new_known`. Subtracting "
          "a masked column from its parent can reveal a small count: do not publish such "
          "differences.",
          "- Rule 1 ⊇ rule 2 (rule 2 needs one diagnosis date, rule 1 any): subtracting "
          "gives 1-date-only counts.",
          "- Per-disease background denominators are withheld: each equals the background "
          "total minus that disease's background cases, so publishing them would reveal "
          "small case counts by subtraction. Background numerators are withheld for the same "
          "reason. Rates are shown only where every count "
          "behind them is ≥ 20.", ""]
    return "\n".join(L)
