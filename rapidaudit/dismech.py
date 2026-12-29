"""DisMech reader: one YAML file per disorder under kb/disorders/ (monarch-initiative/dismech,
CC-BY), pinned to a commit. Yields Mondo-keyed disorders with their HPO phenotypes and the
curated frequency bin of each.
"""
from __future__ import annotations

import shutil
import tarfile
from collections import Counter
from dataclasses import dataclass
from pathlib import Path
from typing import Iterable

import yaml

from rapidaudit.aou import download_url_cached

DISMECH_COMMIT = "3038dfcf845af3f865ea67513fbfe1e1aa95cc5c"
FREQUENT_BINS = frozenset({"OBLIGATE", "VERY_FREQUENT", "FREQUENT"})

# Most to least frequent; None (unstated) ranks last.
_FREQ_ORDER = ["OBLIGATE", "VERY_FREQUENT", "FREQUENT", "OCCASIONAL", "VERY_RARE", "EXCLUDED"]
_MONDO_ROOT = "MONDO:0000001"
_URL = "https://codeload.github.com/monarch-initiative/dismech/tar.gz/{commit}"


@dataclass(frozen=True)
class Phenotype:
    hp_id: str | None
    name: str
    frequency: str | None
    diagnostic: bool


@dataclass(frozen=True)
class Disorder:
    mondo_id: str
    name: str
    category: str | None
    files: tuple[str, ...]
    phenotypes: tuple[Phenotype, ...]


def _rank(freq: str | None) -> int:
    return _FREQ_ORDER.index(freq) if freq in _FREQ_ORDER else len(_FREQ_ORDER)


def _term_id(node) -> str | None:
    term = node.get("term") if isinstance(node, dict) else None
    tid = term.get("id") if isinstance(term, dict) else None
    return tid if isinstance(tid, str) else None


def parse_disorder(text: str, file: str) -> Disorder | str:
    """A Disorder, or the skip reason: parse_error, no_disease_term, not_mondo."""
    try:
        doc = yaml.load(text, Loader=getattr(yaml, "CSafeLoader", yaml.SafeLoader))
    except yaml.YAMLError:
        return "parse_error"
    if not isinstance(doc, dict):
        return "parse_error"
    dt = doc.get("disease_term")
    if not isinstance(dt, dict) or _term_id(dt) is None:
        return "no_disease_term"
    mondo = _term_id(dt).strip()
    if not mondo.startswith("MONDO:") or mondo == _MONDO_ROOT:
        return "not_mondo"
    phenos = []
    for p in doc.get("phenotypes") or []:
        if not isinstance(p, dict):
            continue
        hp = _term_id(p.get("phenotype_term"))
        freq = p.get("frequency")
        phenos.append(Phenotype(
            hp_id=hp.strip() if hp else None,
            name=str(p.get("name") or ""),
            frequency=freq if freq in _FREQ_ORDER else None,
            diagnostic=p.get("diagnostic") is True))
    cat = doc.get("category")
    return Disorder(mondo_id=mondo, name=str(doc.get("name") or ""),
                    category=cat if isinstance(cat, str) else None,
                    files=(file,), phenotypes=tuple(phenos))


def _merge(group: list[Disorder]) -> Disorder:
    group = sorted(group, key=lambda d: d.files)
    merged: dict[object, Phenotype] = {}
    for d in group:
        for p in d.phenotypes:
            key = p.hp_id if p.hp_id else ("name", p.name)
            old = merged.get(key)
            if old is None:
                merged[key] = p
            else:
                best = p if _rank(p.frequency) < _rank(old.frequency) else old
                merged[key] = Phenotype(best.hp_id, best.name, best.frequency,
                                        old.diagnostic or p.diagnostic)
    first = group[0]
    return Disorder(first.mondo_id, first.name, first.category,
                    tuple(sorted(f for d in group for f in d.files)),
                    tuple(merged.values()))


def load_disorders(paths: Iterable[Path]) -> tuple[list[Disorder], dict[str, int]]:
    """Parse files; disorders sorted by mondo_id, files sharing a Mondo id merged. Skip counts
    by reason, plus `merged_duplicate` (extra files folded into an existing disorder)."""
    skips: Counter[str] = Counter()
    by_id: dict[str, list[Disorder]] = {}
    for path in sorted(Path(p) for p in paths):
        try:
            text = path.read_text(encoding="utf-8")
        except UnicodeDecodeError:
            skips["parse_error"] += 1
            continue
        res = parse_disorder(text, path.name)
        if isinstance(res, str):
            skips[res] += 1
        else:
            by_id.setdefault(res.mondo_id, []).append(res)
    out = []
    for mid in sorted(by_id):
        group = by_id[mid]
        if len(group) > 1:
            skips["merged_duplicate"] += len(group) - 1
            out.append(_merge(group))
        else:
            out.append(group[0])
    return out, dict(skips)


def fetch_disorders(commit: str, cache_dir: Path) -> list[Path]:
    """Download the pinned DisMech tarball (~1.6 GB, the whole repository) and extract
    kb/disorders/*.yaml into cache_dir/dismech-<commit[:12]>/disorders/ (skipped if
    already there). The tarball is deleted once extracted: the folder is the cache."""
    cache_dir = Path(cache_dir)
    root = cache_dir / f"dismech-{commit[:12]}"
    dest = root / "disorders"
    if not dest.is_dir():
        tarball = download_url_cached(_URL.format(commit=commit),
                                      f"dismech-{commit[:12]}.tar.gz", cache_dir)
        tmp = root / "disorders.partial"
        shutil.rmtree(tmp, ignore_errors=True)
        tmp.mkdir(parents=True)
        with tarfile.open(tarball) as tf:
            for m in tf.getmembers():
                parts = m.name.split("/")
                if (m.isfile() and len(parts) == 4 and parts[1:3] == ["kb", "disorders"]
                        and parts[3].endswith(".yaml")):
                    src = tf.extractfile(m)
                    (tmp / parts[3]).write_bytes(src.read())
        tmp.rename(dest)
        Path(tarball).unlink(missing_ok=True)
    return sorted(dest.glob("*.yaml"))
