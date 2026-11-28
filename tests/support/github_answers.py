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
