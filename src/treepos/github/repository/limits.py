"""What an org's plan doesn't offer a repo: a wiki or auto-merge on one that isn't public, on
GitHub Free (research's GitHub facts, `04-repositories`). GitHub takes either write and leaves
the setting off, as the sandbox showed, so each declared on, where the plan doesn't offer it, is
left out and refused, never planned to be ignored. A plan that can't be read can't be told to
offer them, so they're refused there too. Turning one off needs no plan.
"""

from dataclasses import replace

from treepos.core.codes import Code
from treepos.core.live import OrgPlan
from treepos.framework.notice import Notice
from treepos.github.repository.model import Repo, Visibility

FREE = "free"  # GitHub's name for the Free plan, as an org's reads
PAID_WHEN_PRIVATE = {"has_wiki": "a wiki", "allow_auto_merge": "auto-merge"}  # by setting


def offered(plan: OrgPlan, visibility: Visibility) -> bool:
    """Whether `plan` gives a repo of `visibility` the settings `PAID_WHEN_PRIVATE` names."""
    return visibility == "public" or (isinstance(plan, str) and plan != FREE)


def limits(desired: Repo, plan: OrgPlan) -> tuple[Repo, tuple[Notice, ...]]:
    if offered(plan, desired.visibility):
        return desired, ()
    gated = [name for name in PAID_WHEN_PRIVATE if getattr(desired.provider, name) is True]
    if not gated:
        return desired, ()
    left = desired.provider.model_copy(update=dict.fromkeys(gated))
    notices = tuple(
        Notice(Code.PLAN_LIMITATION, {"setting": name, "problem": _problem(name, plan)})
        for name in gated
    )
    return replace(desired, provider=left), notices


def _problem(name: str, plan: OrgPlan) -> str:
    what = PAID_WHEN_PRIVATE[name]
    if isinstance(plan, str):
        return (
            f"a repo that isn't public can't have {what} on GitHub Free: make it public, or leave"
            f" {name} out"
        )
    return (
        f"a repo that isn't public has {what} only on a paid plan, and the org's plan can't be"
        f" read: {plan.reason}"
    )
