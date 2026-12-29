"""Toy world for the Twenty Questions audit tests (data only; extended by later tasks).

Mondo:  MONDO:0000001 (root) -> MONDO:0700096 -> A MONDO:0000100 (depth 2)
        -> NP MONDO:0000200 (3) -> NPC MONDO:0000300 (4)
HPO:    HP:0000001 -> X HP:0000010 -> Y HP:0000011;  Z HP:0000020;  Q HP:0000030
        (HP:0009999 is absent from hp.obo)
Links:  step 2 concept 800 -> NP, 900 -> NPC; step 4 concept 700 -> A;
        step 1 concept 555 -> NPC (a SOURCE concept id, ignored for standard sets).
HPO rows: 100 -> Y (hpo); 200 -> Z (mondo-flagged); 900 -> Q (hpo; it is NPC's label concept).
OMOP descendants (self rows included): 100 -> {100, 101}; 200 -> {200}; 900 -> {900}.
Disorders (sorted by mondo_id, so d_idx 0 = NP, 1 = NPC).
"""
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
         (700, "MONDO:0000100", 4), (555, "MONDO:0000300", 1)],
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
