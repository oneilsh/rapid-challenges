import pandas as pd
import pytest

from rapidaudit.aou_mondo_sssom import hpo_rows, ladder_links, read_sssom


def _main(rows):
    return pd.DataFrame(rows, columns=["aou_rung", "object_id", "omop_concept_id"]).astype(
        {"omop_concept_id": str})


def _climb(rows):
    return pd.DataFrame(rows, columns=["aou_rung", "object_id", "omop_concept_id"]).astype(
        {"omop_concept_id": str})


def _hpo(rows):
    return pd.DataFrame(rows, columns=["object_id", "ladder_resolution", "omop_concept_id"]).astype(
        {"omop_concept_id": str})


def test_ladder_links_rungs_and_keys():
    main = _main([("source_exact", "MONDO:1", "10"), ("standard_exact", "MONDO:1", "20")])
    climb = _climb([("climb", "MONDO:2", "30")])
    out = ladder_links(main, climb, _hpo([]))
    assert out["concept_id"].dtype == "int64"
    assert sorted(map(tuple, out[["concept_id", "mondo_id", "step"]].values.tolist())) == [
        (10, "MONDO:1", 1), (20, "MONDO:1", 2), (30, "MONDO:2", 4)]


def test_ladder_links_allows_source_sharing_standard_key():
    main = _main([("source_exact", "MONDO:1", "20"), ("standard_exact", "MONDO:2", "20")])
    assert len(ladder_links(main, _climb([]), _hpo([]))) == 2


def test_ladder_links_rejects_overlap():
    main = _main([("standard_exact", "MONDO:1", "20")])
    with pytest.raises(ValueError, match="disjoint"):
        ladder_links(main, _climb([("climb", "MONDO:2", "20")]), _hpo([]))
    with pytest.raises(ValueError, match="disjoint"):
        ladder_links(_main([]), _climb([("climb", "MONDO:2", "40")]),
                     _hpo([("HP:1", "hpo", "40")]))


def test_ladder_links_hpo_mondo_resolution_not_a_standard_key():
    out = ladder_links(_main([]), _climb([("climb", "MONDO:2", "40")]),
                       _hpo([("HP:1", "mondo", "40")]))
    assert len(out) == 1


def test_hpo_rows_keeps_both_resolutions():
    out = hpo_rows(_hpo([("HP:1", "hpo", "5"), ("HP:2", "mondo", "6"), ("HP:3", "hpo", "5")]))
    assert list(out.columns) == ["concept_id", "hp_id", "ladder_resolution"]
    assert out["concept_id"].dtype == "int64"
    assert sorted(zip(out.concept_id, out.hp_id, out.ladder_resolution)) == [
        (5, "HP:1", "hpo"), (5, "HP:3", "hpo"), (6, "HP:2", "mondo")]


def test_read_sssom_skips_yaml_header(tmp_path):
    p = tmp_path / "x.tsv"
    p.write_text("# curie_map:\n#   HP: \"http://x/\"\nobject_id\tomop_concept_id\nMONDO:1\t007\n")
    df = read_sssom(p)
    assert list(df.columns) == ["object_id", "omop_concept_id"]
    assert df.omop_concept_id.tolist() == ["007"]
