import pytest

from ale_amend.commands.build import check_applies
from ale_amend.patches import StackRegistry


@pytest.mark.upstream
@pytest.mark.parametrize("stack", StackRegistry.load().names)
def test_stack_applies_in_order(stack):
    results = check_applies(stack)
    assert not [r for r in results if "FAILED" in r], results
