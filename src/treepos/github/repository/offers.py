"""What each plan offers a repo, as GitHub's plans do (research's GitHub facts, `04-repositories`
and `05-branches-rulesets-and-reviews`): a wiki, auto-merge or rulesets on one that isn't public
only on a paid plan, GitHub taking a wiki or auto-merge write on GitHub Free and leaving the setting
off, as the sandbox showed. A plan the account can't see is none."""

from treepos.github.organization.model import FREE
from treepos.github.repository.model import Visibility

PAID_WHEN_PRIVATE = {"has_wiki": "a wiki", "allow_auto_merge": "auto-merge"}  # by setting


def offered(plan: str | None, visibility: Visibility) -> bool:
    """Whether `plan`, none where it's unseen, gives a repo of `visibility` the settings
    `PAID_WHEN_PRIVATE` names."""
    return visibility == "public" or (plan is not None and plan != FREE)
