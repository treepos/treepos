"""The in-memory GitHub's store: each org's plan, teams, members, team members, repos, teams' access
to repos and custom property definitions, and the IDs GitHub would give. An org is on GitHub Free,
as a new one is, unless it's given another plan, or none, as for an account that can't see it, and
has GitHub's settings for a new org unless given others. A team keeps its members by its ID, so a
renamed team keeps them and a deleted one's are gone; someone who leaves the org leaves its teams. A
team's access to a repo is kept by both IDs, so it stays with a renamed repo or team, and GitHub
holds none for a deleted one. It's written to as `creator`, the account GitHub makes a maintainer of
each team it creates, or as none, as by an App's installation.
"""

from collections.abc import Iterable
from dataclasses import replace
from itertools import count

from treepos.github.mark_properties.model import Definition
from treepos.github.org_member.model import OrgMember
from treepos.github.organization.model import FREE
from treepos.github.organization.provider import TEXT
from treepos.github.repository.address import at
from treepos.github.repository.model import Repo
from treepos.github.ruleset.model import Ruleset
from treepos.github.team.model import Team
from treepos.github.team.nesting import nests
from treepos.github.team_access.model import Role as AccessRole
from treepos.github.team_access.model import TeamAccess
from treepos.github.team_member.model import Role as TeamRole
from treepos.github.team_member.model import TeamMember
from treepos.ports.github import ReadError

NEW_ORG: dict[str, object] = {
    "default_repository_permission": "read",
    "members_can_create_repositories": True,
    "members_can_create_public_repositories": True,
    "members_can_create_private_repositories": True,
    "has_organization_projects": True,
    "has_repository_projects": True,
    "members_can_create_pages": True,
    "members_can_create_public_pages": True,
    "members_can_fork_private_repositories": False,
    "web_commit_signoff_required": False,
    **dict.fromkeys(TEXT),
}
"""An org's settings as GitHub gives a new one, as the sandbox's showed: its text settings empty."""


class MemoryGitHub:
    def __init__(self, orgs: Iterable[str], *, creator: int | None = None) -> None:
        self.creator = creator
        self._teams: dict[str, dict[str, Team]] = {org: {} for org in orgs}
        self._members: dict[str, dict[int, OrgMember]] = {org: {} for org in self._teams}
        self._in_teams: dict[str, dict[tuple[int, int], TeamRole]] = {o: {} for o in self._teams}
        self._repos: dict[str, dict[int, Repo]] = {org: {} for org in self._teams}
        self._properties: dict[str, dict[str, Definition]] = {o: {} for o in self._teams}
        # by org, each repo's rulesets by the repo's ID, each by its own
        self._rulesets: dict[str, dict[int, dict[int, Ruleset]]] = {o: {} for o in self._teams}
        # by org, each team's role on a repo, by the repo's ID and the team's
        self._access: dict[str, dict[tuple[int, int], AccessRole]] = {o: {} for o in self._teams}
        self.plans: dict[str, str | None] = dict.fromkeys(self._teams, FREE)
        self._settings: dict[str, dict[str, object]] = {o: dict(NEW_ORG) for o in self._teams}
        self._ids = count(1)
        self._repo_ids = count(1)  # GitHub numbers repos apart from teams
        self._ruleset_ids = count(1)

    @property
    def orgs(self) -> tuple[str, ...]:
        return tuple(self._teams)

    def teams(self, org: str) -> dict[str, Team]:
        """The org's teams by slug: the store's own, changed in place."""
        if org not in self._teams:
            raise ReadError(f"there's no org {org}")
        return self._teams[org]

    def members(self, org: str) -> dict[int, OrgMember]:
        """The org's members and invitees by account ID: the store's own, changed in place."""
        if org not in self._members:
            raise ReadError(f"there's no org {org}")
        return self._members[org]

    def seed_members(self, org: str, members: Iterable[OrgMember]) -> None:
        """Start the org with these members and invitees, as if added earlier; an account twice is
        refused."""
        seeded = self.members(org)
        for member in members:
            if member.account in seeded:
                raise ValueError(f"account {member.account} is seeded twice")
            seeded[member.account] = member

    def remove_member(self, org: str, account: int) -> None:
        """Account `account` out of the org, or its invitation cancelled, and out of its teams."""
        del self.members(org)[account]
        memberships = self._in_teams[org]
        for key in [key for key in memberships if key[1] == account]:
            del memberships[key]

    def team_members(self, org: str) -> dict[tuple[int, int], TeamRole]:
        """Each team's members, by team ID and account ID: the store's own, changed in place. A
        deleted team's are kept, but no team has its ID."""
        self.members(org)  # an org there's none of is a read error
        return self._in_teams[org]

    def held_team_members(self, org: str) -> list[TeamMember]:
        """Each team's members as GitHub holds them, by the team's slug: a team's creator as its
        maintainer, though an org owner is read as a plain member."""
        slugs = {team.id: slug for slug, team in self.teams(org).items()}
        return [
            TeamMember(slugs[team_id], account, role)
            for (team_id, account), role in self.team_members(org).items()
            if team_id in slugs
        ]

    def seed_team_members(self, org: str, members: Iterable[TeamMember]) -> None:
        """Start the org's teams with these members, as if added earlier; one in no team, not in
        the org, or in a team twice, is refused."""
        teams, in_org = self.teams(org), self.members(org)
        for member in members:
            if member.team not in teams:
                raise ValueError(f"account {member.account}'s team {member.team} isn't there")
            if member.account not in in_org:
                raise ValueError(f"account {member.account} is in team {member.team}, not the org")
            team_id = teams[member.team].id
            assert team_id is not None  # every team the store holds has one
            if (team_id, member.account) in self._in_teams[org]:
                raise ValueError(f"account {member.account} is in team {member.team} twice")
            self._in_teams[org][(team_id, member.account)] = member.role

    def accept(self, org: str, account: int) -> None:
        """Account `account` accepts its invitation, as only they can."""
        members = self.members(org)
        members[account] = replace(members[account], pending=False)

    def repos(self, org: str) -> dict[int, Repo]:
        """The org's repos by ID, archived ones too: the store's own, changed in place."""
        self.members(org)  # an org there's none of is a read error
        return self._repos[org]

    def plan(self, org: str) -> str | None:
        """The org's plan, or none where it can't be seen."""
        self.members(org)
        return self.plans[org]

    def settings(self, org: str) -> dict[str, object]:
        """The org's settings by GitHub's name: the store's own, changed in place."""
        self.members(org)
        return self._settings[org]

    def properties(self, org: str) -> dict[str, Definition]:
        """The custom property definitions the org holds, by name: the store's own, changed in
        place."""
        self.members(org)
        return self._properties[org]

    def rulesets(self, org: str) -> dict[int, dict[int, Ruleset]]:
        """The org's rulesets, by their repo's ID, each by its own: the store's own, changed in
        place."""
        self.members(org)
        return self._rulesets[org]

    def new_ruleset_id(self) -> int:
        return next(self._ruleset_ids)

    def team_access(self, org: str) -> dict[tuple[int, int], AccessRole]:
        """Each team's role on a repo, by the repo's ID and the team's: the store's own, changed in
        place. A deleted repo's or team's are kept, but nothing has its ID."""
        self.members(org)
        return self._access[org]

    def held_team_access(self, org: str) -> list[TeamAccess]:
        """Each team's access to a repo as GitHub holds it, by the repo's name and the team's
        slug."""
        repos = self.repos(org)
        slugs = {team.id: slug for slug, team in self.teams(org).items()}
        return [
            TeamAccess(repos[repo_id].name, slugs[team_id], role)
            for (repo_id, team_id), role in self.team_access(org).items()
            if repo_id in repos and team_id in slugs
        ]

    def seed_team_access(self, org: str, granted: Iterable[TeamAccess]) -> None:
        """Start the org's repos with these teams' access, as if granted earlier; one on a repo or
        for a team that isn't there, or twice, is refused."""
        teams = self.teams(org)
        repos = {at(repo.name): repo_id for repo_id, repo in self.repos(org).items()}
        for access in granted:
            if access.team not in teams or at(access.repo) not in repos:
                raise ValueError(f"team {access.team} or repo {access.repo} isn't there")
            team_id = teams[access.team].id
            assert team_id is not None  # every team the store holds has one
            key = (repos[at(access.repo)], team_id)
            if key in self._access[org]:
                raise ValueError(f"team {access.team} has access to {access.repo} twice")
            self._access[org][key] = access.role

    def seed_repos(self, org: str, repos: Iterable[Repo]) -> None:
        """Start the org with these repos, as if made earlier, each keeping its ID or given the
        next. Two with one name, ignoring case, or one ID, are refused. The custom properties a repo
        holds values of are the org's to define apart."""
        seeded = self.repos(org)
        for repo in repos:
            if any(at(r.name) == at(repo.name) for r in seeded.values()):
                raise ValueError(f"two seeded repos are named {repo.name}")
            if repo.id is not None and repo.id in seeded:
                raise ValueError(f"two seeded repos have the ID {repo.id}")
            made = repo if repo.id is not None else replace(repo, id=self.new_repo_id())
            seeded[made.id or 0] = made
        self._repos_past(max(seeded, default=0))

    def new_id(self) -> int:
        return next(self._ids)

    def new_repo_id(self) -> int:
        return next(self._repo_ids)

    def _repos_past(self, taken: int) -> None:
        """Give no repo ID up to `taken` again, so a seeded one is never handed out twice."""
        upcoming = next(self._repo_ids)
        self._repo_ids = count(max(upcoming, taken + 1))

    def seed_teams(self, org: str, teams: Iterable[Team]) -> None:
        """Start the org with these teams, as if made earlier, each given an ID. A starting state
        GitHub couldn't hold is refused."""
        seeded = self.teams(org)
        for team in teams:
            if team.slug in seeded:
                raise ValueError(f"two seeded teams have the slug {team.slug}")
            seeded[team.slug] = replace(team, id=self.new_id())
        for team in seeded.values():
            if team.parent is not None and team.parent not in seeded:
                raise ValueError(f"{team.name} has no parent team {team.parent}")
            if team.parent is not None and not (
                nests(team.privacy) and nests(seeded[team.parent].privacy)
            ):
                raise ValueError(f"{team.name} is under {team.parent}, so neither can be secret")
