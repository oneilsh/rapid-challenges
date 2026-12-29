from rapidaudit.hpo import children_of, descendants, parse_hpo_dag

OBO = """format-version: 1.2

[Term]
id: HP:1
name: root

[Term]
id: HP:2
name: child
is_a: HP:1 {source="x"} ! root

[Term]
id: HP:3
name: grandchild
is_a: HP:2 ! child

[Term]
id: HP:4
name: gone
is_obsolete: true
is_a: HP:1

[Typedef]
id: part_of
"""


def test_parse_hpo_dag_drops_obsolete():
    labels, parents = parse_hpo_dag(OBO)
    assert labels == {"HP:1": "root", "HP:2": "child", "HP:3": "grandchild"}
    assert parents == {"HP:1": [], "HP:2": ["HP:1"], "HP:3": ["HP:2"]}


def test_descendants_includes_root():
    _, parents = parse_hpo_dag(OBO)
    kids = children_of(parents)
    assert kids["HP:1"] == ["HP:2"]
    assert descendants(kids, "HP:1") == {"HP:1", "HP:2", "HP:3"}
    assert descendants(kids, "HP:3") == {"HP:3"}
