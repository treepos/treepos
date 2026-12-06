"""Each setting treepos writes is in its contract's `EACH`, or in `NOT_IN_EACH` with the reason, so
one added without a test of its own fails here."""

from tests.contracts import organizations, repos, teams
from treepos.github.organization.settings import SETTINGS as ORG_SETTINGS
from treepos.github.repository.provider import PROVIDER as REPO_PROVIDER
from treepos.github.repository.settings import SETTINGS as REPO_SETTINGS
from treepos.github.team.settings import SETTINGS as TEAM_SETTINGS


def test_every_repo_setting_has_a_change_of_its_own_or_a_reason() -> None:
    changed = {name for _, changes in repos.EACH for name in changes}
    assert {*REPO_SETTINGS, *REPO_PROVIDER} - changed == set(repos.NOT_IN_EACH)


def test_every_org_setting_has_a_change_of_its_own_or_a_reason() -> None:
    changed = {name for values in organizations.EACH for name in values}
    assert set(ORG_SETTINGS) - changed == set(organizations.NOT_IN_EACH)


def test_every_team_setting_has_a_change_of_its_own_or_a_reason() -> None:
    changed = {name for _, changes in teams.EACH for name in changes}
    assert set(TEAM_SETTINGS) - changed == set(teams.NOT_IN_EACH)
