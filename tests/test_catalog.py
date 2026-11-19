import pytest

from ale_amend.patches import PatchCatalog, StackRegistry


@pytest.fixture(scope="module")
def catalog():
    return PatchCatalog.load()


@pytest.fixture(scope="module")
def stacks(catalog):
    return StackRegistry.load(catalog)


def test_catalog_is_consistent(catalog):
    assert catalog.validate() == []


def test_every_stack_resolves(stacks):
    for name in stacks.names:
        stacks.get(name)


def test_full_stack_order(stacks):
    full = stacks.get("full").ids
    assert full[:2] == ["R", "P60"]
    assert full.index("P3") < full.index("P2")          # P2 reads P3's capability map
    assert full.index("CL3") < full.index("CL4") < full.index("CL1b") < full.index("B1")


def test_adopted_patches_are_in_full(catalog, stacks):
    full = set(stacks.get("full").ids)
    adopted = {p.id for p in catalog if p.status == "adopted" and p.family in ("harness", "contract", "checker")}
    assert adopted - full <= {"P4b"}                     # P4b lives in full_p4b


def test_lineage_picks_the_right_diff(catalog, stacks):
    p14 = catalog["P14"]
    assert stacks.get("full").diff(p14).name == "patch.full.diff"
    assert stacks.get("p14").diff(p14).name == "patch.p14.diff"
    resp = catalog["RESP"]
    assert stacks.get("U").diff(resp).name == "patch.U.diff"
    assert stacks.get("full_p4b").diff(resp).name == "patch.full_p4b.diff"


def test_grader_stack_holds_every_grader_patch(catalog, stacks):
    graders = set(stacks.get("graders").ids)
    assert {p.id for p in catalog.by_family("grader")} <= graders


def test_dependencies_precede(stacks):
    for name in stacks.names:
        seen = set()
        for p in stacks.get(name).patches:
            assert set(p.depends_on) <= seen, (name, p.id)
            seen.add(p.id)
