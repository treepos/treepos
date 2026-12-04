"""The `revision` contract 0.1: every implementation says which version of a repo is read."""

import pytest

from treepos.kinds.revision.spec_0_1 import RevisionSpec0_1


def test_the_contract_itself_reads_no_version_its_implementations_say_which() -> None:
    with pytest.raises(NotImplementedError):
        RevisionSpec0_1().revision()
