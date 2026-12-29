"""aou-on-mondo's guarded OMOP -> Mondo mapping, read from its SSSOM TSV release files
(github.com/oneilsh/aou-on-mondo), pinned by release tag and sha256.

`ladder_links` flattens the main, climb and HPO files into one (concept, Mondo, step)
frame. Step 1 (source_exact) is keyed on SOURCE concepts; steps 2 (standard_exact) and 4
(climb), and the HPO rows resolved at the `hpo` step, are keyed on STANDARD concepts and
must not share a concept.
"""
from __future__ import annotations

from pathlib import Path

import pandas as pd

from rapidaudit.aou import download_url_cached

RELEASE = "mapping-guards-v6-2026-12-29-r2"
FILES = {
    "aou_mondo.sssom.tsv": "06e7294cb4ee1c3d25746725f5171fa16253de099a0404536cd3b894e6b4e4d2",
    "aou_mondo_hpo.sssom.tsv": "bf77e67b31c52131f79010a14ce77e61d3fd592358bb4dd47f52e50ed245de7e",
    "aou_mondo_climb.sssom.tsv": "266f07e2b253570dc996444ad05e60af1583f29abb22fb1cc5ddc004f0e445e8",
}
_URL = "https://github.com/oneilsh/aou-on-mondo/releases/download/{release}/{name}"
_STEP = {"source_exact": 1, "standard_exact": 2, "climb": 4}


def fetch_release(cache_dir: Path) -> dict[str, Path]:
    """Download (or reuse) the three release files, hash-checked; `{file name: path}`."""
    return {name: download_url_cached(_URL.format(release=RELEASE, name=name), name,
                                      Path(cache_dir), sha256=sha)
            for name, sha in FILES.items()}


def read_sssom(path) -> pd.DataFrame:
    """An SSSOM TSV with its leading `#` YAML metadata lines dropped; all columns strings."""
    return pd.read_csv(path, sep="\t", comment="#", dtype=str)


def _links(df: pd.DataFrame, step_of) -> pd.DataFrame:
    return pd.DataFrame({
        "concept_id": df["omop_concept_id"].astype("int64"),
        "mondo_id": df["object_id"].astype(str),
        "step": df["aou_rung"].map(step_of).astype("int64"),
    })


def ladder_links(main: pd.DataFrame, climb: pd.DataFrame, hpo: pd.DataFrame) -> pd.DataFrame:
    """Columns `concept_id int64, mondo_id str, step int` (1 source_exact, 2 standard_exact,
    4 climb). A concept may carry several Mondo labels. Raises ValueError unless the
    standard-keyed rungs (standard_exact, HPO rows resolved at `hpo`, climb) are disjoint;
    source_exact is keyed on source concepts and may share ids with them."""
    main = main[main["aou_rung"].isin(["source_exact", "standard_exact"])]
    climb = climb[climb["aou_rung"] == "climb"]
    out = pd.concat([_links(main, _STEP.get), _links(climb, _STEP.get)], ignore_index=True)

    standard = out.loc[out["step"] == 2, "concept_id"].drop_duplicates()
    hpo_ids = hpo.loc[hpo["ladder_resolution"] == "hpo", "omop_concept_id"].astype("int64").drop_duplicates()
    climb_ids = out.loc[out["step"] == 4, "concept_id"].drop_duplicates()
    keyed = pd.concat([standard, hpo_ids, climb_ids])
    dup = keyed[keyed.duplicated()]
    if len(dup):
        raise ValueError("standard-keyed rungs (standard_exact, hpo, climb) are not disjoint: "
                         f"{len(dup)} concept(s), e.g. {sorted(dup.unique())[:5]}")
    return out.reset_index(drop=True)


def hpo_rows(hpo: pd.DataFrame) -> pd.DataFrame:
    """Columns `concept_id int64, hp_id str, ladder_resolution str` (`hpo` or `mondo`)."""
    return pd.DataFrame({
        "concept_id": hpo["omop_concept_id"].astype("int64"),
        "hp_id": hpo["object_id"].astype(str),
        "ladder_resolution": hpo["ladder_resolution"].astype(str),
    }).reset_index(drop=True)
