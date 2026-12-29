"""HPO hierarchy from a pinned `hp.obo` release: labels, is_a parents, descendants."""
from __future__ import annotations

from pathlib import Path

from rapidaudit.aou import download_url_cached

HPO_VERSION = "2026-06-23"
_URL = "https://purl.obolibrary.org/obo/hp/releases/{v}/hp.obo"


def fetch_hpo_obo(version: str, cache_dir: Path) -> Path:
    """Download (or reuse) `hp.obo` for a release; no pinned hash."""
    return download_url_cached(_URL.format(v=version), f"{version}_hp.obo", Path(cache_dir))


# parse_hpo_dag: copied from monarch/aou-on-mondo aou_mondo/hpo.py @ b7ed5fb, itself ported
# from charmpheno:main:analysis/cloud/mondo_usage_cloud.py (commit 7f7883c).
def parse_hpo_dag(obo_text: str) -> tuple[dict, dict]:
    """`hp.obo` -> `(labels {HP:id: name}, parents {HP:id: [is_a parents]})`, obsolete
    terms dropped."""
    labels, parents = {}, {}
    hp_id = hp_name = None
    par: list = []
    obsolete = in_term = False

    def _flush():
        if in_term and hp_id and hp_id.startswith("HP:") and not obsolete:
            labels[hp_id] = hp_name or hp_id
            parents[hp_id] = list(par)

    for raw in obo_text.splitlines():
        line = raw.rstrip()
        if line == "[Term]":
            _flush()
            in_term, hp_id, hp_name, par, obsolete = True, None, None, [], False
            continue
        if line.startswith("[") and line.endswith("]"):
            _flush()
            in_term = False
            continue
        if not in_term:
            continue
        if line.startswith("id:"):
            hp_id = line[3:].strip()
        elif line.startswith("name:"):
            hp_name = line[5:].strip()
        elif line.startswith("is_obsolete:") and line.split(":", 1)[1].strip() == "true":
            obsolete = True
        elif line.startswith("is_a:"):
            p = line[5:].strip().split("{")[0].split(" ! ")[0].strip()
            if p.startswith("HP:"):
                par.append(p)
    _flush()
    return labels, parents


def children_of(parents: dict) -> dict[str, list[str]]:
    """Invert `parents` into `{parent: [children]}`."""
    kids: dict[str, list[str]] = {}
    for child, ps in parents.items():
        for p in ps:
            kids.setdefault(p, []).append(child)
    return kids


def descendants(children: dict, root: str) -> set[str]:
    """`root` and everything below it."""
    seen, stack = {root}, [root]
    while stack:
        for c in children.get(stack.pop(), ()):
            if c not in seen:
                seen.add(c)
                stack.append(c)
    return seen
