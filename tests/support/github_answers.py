"""GitHub's REST answers, written from its published schema with every field it requires."""

from typing import Any

API = "https://api.github.com"


def user(id: int, login: str) -> dict[str, Any]:
    """A user as a list of members gives one."""
    url = f"{API}/users/{login}"
    return {
        "login": login,
        "id": id,
        "node_id": f"U_{id}",
        "avatar_url": f"https://avatars.githubusercontent.com/u/{id}",
        "gravatar_id": "",
        "url": url,
        "html_url": f"https://github.com/{login}",
        "followers_url": f"{url}/followers",
        "following_url": f"{url}/following{{/other_user}}",
        "gists_url": f"{url}/gists{{/gist_id}}",
        "starred_url": f"{url}/starred{{/owner}}{{/repo}}",
        "subscriptions_url": f"{url}/subscriptions",
        "organizations_url": f"{url}/orgs",
        "repos_url": f"{url}/repos",
        "events_url": f"{url}/events{{/privacy}}",
        "received_events_url": f"{url}/received_events",
        "type": "User",
        "site_admin": False,
    }


def invitation(id: int, login: str | None, role: str) -> dict[str, Any]:
    """An org invitation as the list of pending ones gives it; `id` is the invitation's."""
    return {
        "id": id,
        "login": login,
        "email": None if login else "someone@example.com",
        "role": role,
        "created_at": "2026-11-01T00:00:00Z",
        "inviter": user(1, "will"),
        "team_count": 0,
        "node_id": f"OI_{id}",
        "invitation_teams_url": f"{API}/organizations/1/invitations/{id}/teams",
    }


_REPO_URLS = (
    "archive",
    "assignees",
    "blobs",
    "branches",
    "collaborators",
    "comments",
    "commits",
    "compare",
    "contents",
    "contributors",
    "deployments",
    "downloads",
    "events",
    "forks",
    "git_commits",
    "git_refs",
    "git_tags",
    "issue_comment",
    "issue_events",
    "issues",
    "keys",
    "labels",
    "languages",
    "merges",
    "milestones",
    "notifications",
    "pulls",
    "releases",
    "stargazers",
    "statuses",
    "subscribers",
    "subscription",
    "tags",
    "teams",
    "trees",
    "hooks",
)


def repository(id: int, name: str, **fields: Any) -> dict[str, Any]:
    """A repo as an org's list of repos gives it, private and unarchived unless `fields` say."""
    url = f"{API}/repos/acme/{name}"
    owner = user(1, "acme") | {"type": "Organization"}
    return {
        "id": id,
        "node_id": f"R_{id}",
        "name": name,
        "full_name": f"acme/{name}",
        "owner": owner,
        "private": True,
        "html_url": f"https://github.com/acme/{name}",
        "description": None,
        "fork": False,
        "url": url,
        **{f"{each}_url": f"{url}/{each}" for each in _REPO_URLS},
        "visibility": "private",
        "archived": False,
    } | fields


def team(id: int, slug: str, *, parent: dict[str, Any] | None = None) -> dict[str, Any]:
    """A team as the list endpoint gives it, with every field its schema requires; named as its
    slug is titled."""
    url = f"{API}/organizations/1/team/{id}"
    return {
        "id": id,
        "node_id": f"T_{id}",
        "url": url,
        "html_url": f"https://github.com/orgs/acme/teams/{slug}",
        "members_url": f"{url}/members{{/member}}",
        "repositories_url": f"{url}/repos",
        "name": slug.title(),
        "slug": slug,
        "description": None,
        "privacy": "closed",
        "permission": "pull",
        "type": "organization",
        "parent": parent,
    }


def org(**fields: Any) -> dict[str, Any]:
    """An org as its own read gives it: `acme`, with the fields GitHub always sends beside
    `fields`, which may leave out the plan, as GitHub does for an account that can't see it."""
    url = f"{API}/orgs/acme"
    return {
        "login": "acme",
        "id": 1,
        "node_id": "O_1",
        "url": url,
        "repos_url": f"{url}/repos",
        "events_url": f"{url}/events",
        "hooks_url": f"{url}/hooks",
        "issues_url": f"{url}/issues",
        "members_url": f"{url}/members{{/member}}",
        "public_members_url": f"{url}/public_members{{/member}}",
        "avatar_url": "https://avatars.githubusercontent.com/u/1",
    } | fields


def installation(id: int) -> dict[str, Any]:
    """The App's installation on an org, as its read gives it."""
    return {"id": id}


def membership(state: str, role: str = "member") -> dict[str, Any]:
    """Someone's membership of an org or a team, as its read gives it."""
    return {"state": state, "role": role}


def comparison(status: str) -> dict[str, Any]:
    """A comparison of two commits, with the status GitHub says."""
    return {"status": status, "ahead_by": 0, "behind_by": 0}


def contents(path: str, repo: str = "org-tree", **fields: Any) -> dict[str, Any]:
    """An entry as the contents endpoint gives it: the fields GitHub sends beside `fields`."""
    url = f"{API}/repos/acme/{repo}/contents/{path}"
    return {
        "name": path.rsplit("/", 1)[-1],
        "path": path,
        "sha": "a" * 40,
        "size": 9,
        "url": url,
        "git_url": None,
        "html_url": None,
        "download_url": None,
        "_links": {"self": url, "git": None, "html": None},
    } | fields


def branch(name: str) -> dict[str, Any]:
    """A branch as the list endpoint gives it, with every field its schema requires."""
    return {"name": name, "commit": {"sha": "a" * 40, "url": f"{API}/commits"}, "protected": False}
