"""What an org doesn't offer a ruleset, as `repository/offers.py` says: a repo that isn't
public has rulesets only on a paid plan, the plan being the org's live object's. A plan the
account can't see, or an org that wasn't read, can't be told to offer them, so they're refused
there too.
"""

from treepos.core.codes import Code
from treepos.framework.notice import Notice
from treepos.framework.object_type import Seen
from treepos.github.organization.model import ADDRESS, Org
from treepos.github.repository.offers import offered
from treepos.github.ruleset.model import Ruleset
from treepos.github.type_names import ORGANIZATION


def limits(desired: Ruleset, live: Seen) -> tuple[Notice, ...]:
    org = live.get(ORGANIZATION, {}).get(ADDRESS)
    plan = org.plan if isinstance(org, Org) else None
    if offered(plan, "public" if desired.public else "private"):
        return ()
    if plan is not None:
        problem = "a repo that isn't public can't have rulesets on GitHub Free: make it public"
    else:
        why = "the org wasn't read" if org is None else "the account reading can't see its plan"
        problem = f"a repo that isn't public has rulesets only on a paid plan, and {why}"
    params = {"type": "ruleset", "name": f"{desired.repo}: {desired.name}", "problem": problem}
    return (Notice(Code.PLAN_LIMITATION, params),)
