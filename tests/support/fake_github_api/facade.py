"""Every kind's fake at once, over one shared fake: for a test that spans kinds, such as the fakes'
own, where a call to one kind's endpoint is logged among another's. A test of one kind's adapter
uses that kind's fake."""

from collections.abc import Mapping
from typing import Any, Literal

from tests.support.fake_github_api.mark_properties import FakeMarkPropertiesApi
from tests.support.fake_github_api.org_members import FakeOrgMembersApi
from tests.support.fake_github_api.organization import FakeOrgApi
from tests.support.fake_github_api.repos import FakeReposApi
from tests.support.fake_github_api.rulesets import FakeRulesetsApi
from tests.support.fake_github_api.shared import SharedFake
from tests.support.fake_github_api.team_access import FakeTeamAccessApi
from tests.support.fake_github_api.team_members import FakeTeamMembersApi
from tests.support.fake_github_api.teams import FakeTeamsApi
from treepos.adapters.github_api.api.organization import OrgData
from treepos.adapters.github_api.api.people import InvitationData
from treepos.adapters.github_api.api.repos import RepoData
from treepos.adapters.github_api.api.roles import InviteRole, MemberRole
from treepos.adapters.github_api.api.rulesets import RulesetData
from treepos.adapters.github_api.api.team_access import TeamRepoData
from treepos.adapters.github_api.api.team_members import TeamMemberData
from treepos.adapters.github_api.api.teams import TeamData
from treepos.core.json import JSON
from treepos.github.mark_properties.model import Definition
from treepos.github.repository.model import Visibility
from treepos.github.team.model import Privacy


class FakeGitHubApi:
    def __init__(
        self,
        *orgs: str,
        creator: int | None = None,
        accounts: Mapping[int, str] | None = None,
    ) -> None:
        self.shared = SharedFake(*orgs, creator=creator, accounts=accounts)
        self._teams_fake = FakeTeamsApi(self.shared)
        self._org_members_fake = FakeOrgMembersApi(self.shared)
        self._team_members_fake = FakeTeamMembersApi(self.shared)
        self._repos_fake = FakeReposApi(self.shared)
        self._mark_properties_fake = FakeMarkPropertiesApi(self.shared)
        self._org_fake = FakeOrgApi(self.shared)
        self._rulesets_fake = FakeRulesetsApi(self.shared)
        self._team_access_fake = FakeTeamAccessApi(self.shared)

    def teams(self, org: str) -> list[TeamData]:
        return self.shared.teams(org)

    def create_team(
        self,
        org: str,
        *,
        name: str,
        privacy: Privacy,
        parent_id: int | None,
        provider: Mapping[str, object] | None = None,
    ) -> None:
        self._teams_fake.create_team(
            org, name=name, privacy=privacy, parent_id=parent_id, provider=provider
        )

    def update_team(self, org: str, slug: str, changes: Mapping[str, object]) -> None:
        self._teams_fake.update_team(org, slug, changes)

    def delete_team(self, org: str, slug: str) -> None:
        self._teams_fake.delete_team(org, slug)

    def members(self, org: str, *, role: MemberRole) -> list[int]:
        return self.shared.members(org, role=role)

    def account_id(self, login: str) -> int:
        return self.shared.account_id(login)

    def login(self, account_id: int) -> str:
        return self.shared.login(account_id)

    def invitations(self, org: str) -> list[InvitationData]:
        return self._org_members_fake.invitations(org)

    def invite(self, org: str, account_id: int, *, role: InviteRole) -> None:
        self._org_members_fake.invite(org, account_id, role=role)

    def set_membership(self, org: str, login: str, *, role: MemberRole) -> None:
        self._org_members_fake.set_membership(org, login, role=role)

    def remove_membership(self, org: str, login: str) -> None:
        self._org_members_fake.remove_membership(org, login)

    def omits_from_team_lists(self, *fields: Literal["role", "inherited"]) -> None:
        self._team_members_fake.omits_from_team_lists(*fields)

    def team_members(self, org: str, slug: str) -> list[TeamMemberData]:
        return self._team_members_fake.team_members(org, slug)

    def team_invitations(self, org: str, slug: str) -> list[InvitationData]:
        return self._team_members_fake.team_invitations(org, slug)

    def set_team_membership(self, org: str, slug: str, login: str) -> None:
        self._team_members_fake.set_team_membership(org, slug, login)

    def remove_team_membership(self, org: str, slug: str, login: str) -> None:
        self._team_members_fake.remove_team_membership(org, slug, login)

    def lists_repo_as(self, org: str, name: str, **fields: Any) -> None:
        self._repos_fake.lists_repo_as(org, name, **fields)

    def values_of(self, org: str, repo: str, values: Mapping[str, str | tuple[str, ...]]) -> None:
        self._repos_fake.values_of(org, repo, values)

    def repos(self, org: str) -> list[RepoData]:
        return self._repos_fake.repos(org)

    def property_values(self, org: str) -> dict[int, dict[str, str | tuple[str, ...]]]:
        return self._repos_fake.property_values(org)

    def repo(self, org: str, name: str) -> RepoData:
        return self._repos_fake.repo(org, name)

    def create_repo(
        self, org: str, *, name: str, visibility: Visibility, properties: Mapping[str, str]
    ) -> int:
        return self._repos_fake.create_repo(
            org, name=name, visibility=visibility, properties=properties
        )

    def update_repo(self, org: str, name: str, changes: Mapping[str, object]) -> None:
        self._repos_fake.update_repo(org, name, changes)

    def set_topics(self, org: str, name: str, topics: tuple[str, ...]) -> None:
        self._repos_fake.set_topics(org, name, topics)

    def set_properties(self, org: str, name: str, values: Mapping[str, str]) -> None:
        self._repos_fake.set_properties(org, name, values)

    def property_definitions(self, org: str) -> list[Definition]:
        return self._mark_properties_fake.property_definitions(org)

    def define_properties(self, org: str, definitions: tuple[Definition, ...]) -> None:
        self._mark_properties_fake.define_properties(org, definitions)

    def org(self, org: str) -> OrgData:
        return self._org_fake.org(org)

    def update_org(self, org: str, changes: Mapping[str, object]) -> None:
        self._org_fake.update_org(org, changes)

    def rulesets(self, org: str, repo: str) -> list[RulesetData]:
        return self._rulesets_fake.rulesets(org, repo)

    def create_ruleset(self, org: str, repo: str, body: Mapping[str, JSON]) -> None:
        self._rulesets_fake.create_ruleset(org, repo, body)

    def update_ruleset(
        self, org: str, repo: str, ruleset_id: int, body: Mapping[str, JSON]
    ) -> None:
        self._rulesets_fake.update_ruleset(org, repo, ruleset_id, body)

    def delete_ruleset(self, org: str, repo: str, ruleset_id: int) -> None:
        self._rulesets_fake.delete_ruleset(org, repo, ruleset_id)

    def lists_role_as(self, org: str, team: str, repo: str, role: str | None) -> None:
        self._team_access_fake.lists_role_as(org, team, repo, role)

    def team_repos(self, org: str, slug: str) -> list[TeamRepoData]:
        return self._team_access_fake.team_repos(org, slug)

    def set_team_repo(self, org: str, slug: str, repo: str, permission: str) -> None:
        self._team_access_fake.set_team_repo(org, slug, repo, permission)

    def remove_team_repo(self, org: str, slug: str, repo: str) -> None:
        self._team_access_fake.remove_team_repo(org, slug, repo)
