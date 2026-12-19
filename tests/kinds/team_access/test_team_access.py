"""`team_access`: an entry, its key its team, compared by slug, as GitHub compares team names."""

from tests.support.stub_kinds import kinds
from tests.support.trees import team
from tests.support.walk import built_ok, written

from treepos.core.codes import Code
from treepos.kinds.team import TEAM
from treepos.kinds.team_access import TEAM_ACCESS
from treepos.phases.compile.tree import check_tree

KINDS = kinds(TEAM_ACCESS, TEAM)


def test_one_team_twice_in_a_repo_is_refused_as_github_compares_team_names_by_slug() -> None:
    teams = [
        written("team_access", github={"team": "Platform Devs", "role": "read"}),
        written("team_access", github={"team": "platform-devs", "role": "write"}),
    ]
    config = written(
        "repository_config",
        "api",
        github={"access": {"teams": teams}},
        teams=[team("platform-devs")],
    )
    assert [f.code for f in check_tree(built_ok(config, KINDS))] == [Code.DUPLICATE_ENTRY]
