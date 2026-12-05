"""What an org doesn't offer a repo: a wiki or auto-merge on one that isn't public, on GitHub Free
(research's GitHub facts, `04-repositories`), the plan being the org's live object's. GitHub
takes either write and leaves the setting off, as the sandbox showed, so each declared on where
the plan doesn't offer it is refused, whether or not the repo has it on already, and never
planned to be ignored. A plan the account can't see, or an org that wasn't read, can't be told to
offer them, so they're refused there too. Turning one off needs no plan.
"""

from treepos.core.codes import Code
from treepos.framework.notice import Notice
from treepos.framework.object_type import Seen
from treepos.github.organization.model import ADDRESS, FREE, Org
from treepos.github.organization.type_name import TYPE_NAME as ORGANIZATION
from treepos.github.repository.model import Repo, Visibility

PAID_WHEN_PRIVATE = {"has_wiki": "a wiki", "allow_auto_merge": "auto-merge"}  # by setting


def offered(plan: str | None, visibility: Visibility) -> bool:
    """Whether `plan`, none where it's unseen, gives a repo of `visibility` the settings
    `PAID_WHEN_PRIVATE` names."""
    return visibility == "public" or (plan is not None and plan != FREE)


def limits(desired: Repo, live: Seen) -> tuple[Notice, ...]:
    org = live.get(ORGANIZATION, {}).get(ADDRESS)
    plan = org.plan if isinstance(org, Org) else None
    if offered(plan, desired.visibility):
        return ()
    return tuple(
        Notice(
            Code.PLAN_LIMITATION,
            {
                "type": "repo",
                "name": desired.name,
                "problem": _problem(name, plan, unread=org is None),
            },
        )
        for name in PAID_WHEN_PRIVATE
        if getattr(desired.provider, name) is True
    )


def _problem(name: str, plan: str | None, *, unread: bool) -> str:
    what = PAID_WHEN_PRIVATE[name]
    if plan is not None:
        return (
            f"a repo that isn't public can't have {what} on GitHub Free: make it public, or leave"
            f" {name} out"
        )
    why = "the org wasn't read" if unread else "the account reading can't see its plan"
    return f"a repo that isn't public has {what} only on a paid plan, and {why}"
