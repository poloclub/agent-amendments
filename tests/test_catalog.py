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


def test_dependencies_precede(stacks):
    for name in stacks.names:
        seen = set()
        for p in stacks.get(name).patches:
            assert set(p.depends_on) <= seen, (name, p.id)
            seen.add(p.id)
