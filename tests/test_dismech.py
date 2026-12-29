import io
import tarfile

from rapidaudit import dismech
from rapidaudit.dismech import Disorder, Phenotype, load_disorders, parse_disorder

MARFAN = """
name: Marfan Syndrome
category: Genetic
disease_term:
  preferred_term: Marfan syndrome
  term: {id: "MONDO:0007947", label: Marfan syndrome}
phenotypes:
  - name: Ectopia lentis
    frequency: VERY_FREQUENT
    diagnostic: true
    phenotype_term:
      preferred_term: Ectopia lentis
      term: {id: "HP:0004942", label: Ectopia lentis}
  - name: Tall stature
    frequency: FREQUENT
"""


def test_parse_disorder_reads_mondo_and_phenotypes():
    d = parse_disorder(MARFAN, "Marfan_Syndrome.yaml")
    assert isinstance(d, Disorder)
    assert d.mondo_id == "MONDO:0007947"
    assert d.name == "Marfan Syndrome" and d.category == "Genetic"
    assert d.files == ("Marfan_Syndrome.yaml",)
    assert d.phenotypes == (
        Phenotype("HP:0004942", "Ectopia lentis", "VERY_FREQUENT", True),
        Phenotype(None, "Tall stature", "FREQUENT", False),
    )


def test_parse_disorder_skip_reasons():
    assert parse_disorder("a: [unclosed", "x.yaml") == "parse_error"
    assert parse_disorder("name: X\n", "x.yaml") == "no_disease_term"
    assert parse_disorder("name: X\ndisease_term: {term: {id: 'NCIT:C1'}}\n",
                          "x.yaml") == "not_mondo"
    assert parse_disorder("name: X\ndisease_term: {term: {id: 'MONDO:0000001'}}\n",
                          "x.yaml") == "not_mondo"


def _write(tmp_path, name, text):
    p = tmp_path / name
    p.write_text(text)
    return p


def test_load_disorders_merges_duplicate_mondo(tmp_path):
    a = """
name: A
disease_term: {term: {id: "MONDO:1"}}
phenotypes:
  - {name: p, frequency: FREQUENT, diagnostic: false, phenotype_term: {term: {id: "HP:1"}}}
  - {name: q, frequency: OCCASIONAL, phenotype_term: {term: {id: "HP:2"}}}
"""
    b = """
name: B
disease_term: {term: {id: "MONDO:1"}}
phenotypes:
  - {name: p, frequency: OBLIGATE, diagnostic: true, phenotype_term: {term: {id: "HP:1"}}}
  - {name: r, phenotype_term: {term: {id: "HP:3"}}}
"""
    ps = [_write(tmp_path, "b.yaml", b), _write(tmp_path, "a.yaml", a)]
    ds, skips = load_disorders(ps)
    assert skips == {"merged_duplicate": 1}
    assert len(ds) == 1
    d = ds[0]
    assert d.files == ("a.yaml", "b.yaml")
    by = {p.hp_id: p for p in d.phenotypes}
    assert by["HP:1"].frequency == "OBLIGATE" and by["HP:1"].diagnostic is True
    assert by["HP:2"].frequency == "OCCASIONAL"
    assert by["HP:3"].frequency is None


def test_load_disorders_counts_skips_and_sorts(tmp_path):
    ps = [_write(tmp_path, "m.yaml", MARFAN),
          _write(tmp_path, "bad.yaml", "a: [x"),
          _write(tmp_path, "z.yaml", "name: Z\ndisease_term: {term: {id: 'MONDO:0000005'}}\n")]
    ds, skips = load_disorders(ps)
    assert [d.mondo_id for d in ds] == ["MONDO:0000005", "MONDO:0007947"]
    assert skips == {"parse_error": 1}


def test_unknown_frequency_is_none():
    t = ("name: X\ndisease_term: {term: {id: 'MONDO:5'}}\n"
         "phenotypes:\n  - {name: p, frequency: sometimes}\n")
    d = parse_disorder(t, "x.yaml")
    assert d.phenotypes[0].frequency is None


def test_fetch_disorders_extracts_only_top_level_disorder_yaml(tmp_path, monkeypatch):
    tarball = tmp_path / "dl" / "t.tar.gz"
    tarball.parent.mkdir()
    with tarfile.open(tarball, "w:gz") as tf:
        for name in ["dismech-abc/kb/disorders/A.yaml", "dismech-abc/kb/disorders/sub/B.yaml",
                     "dismech-abc/kb/other/C.yaml", "dismech-abc/README.md"]:
            data = b"name: x\n"
            ti = tarfile.TarInfo(name)
            ti.size = len(data)
            tf.addfile(ti, io.BytesIO(data))
    monkeypatch.setattr(dismech, "download_url_cached", lambda *a, **k: tarball)
    paths = dismech.fetch_disorders("0123456789abcdef", tmp_path / "cache")
    assert [p.name for p in paths] == ["A.yaml"]
    assert paths[0].parent.parent == tmp_path / "cache" / "dismech-0123456789ab"
    assert not tarball.exists()     # ~1.6 GB: removed once extracted
    again = dismech.fetch_disorders("0123456789abcdef", tmp_path / "cache")
    assert [p.name for p in again] == ["A.yaml"]   # the extracted folder is the cache


def test_load_disorders_undecodable_file_is_a_parse_error(tmp_path):
    bad = tmp_path / "bad.yaml"
    bad.write_bytes(b"name: \xff\xfe\n")
    ds, skips = load_disorders([bad, _write(tmp_path, "m.yaml", MARFAN)])
    assert [d.mondo_id for d in ds] == ["MONDO:0007947"] and skips == {"parse_error": 1}
