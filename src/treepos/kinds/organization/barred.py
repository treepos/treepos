"""Who the org keeps out whatever else is wrong in its tree: every suspended account but a
break-glass owner's, who is never removed (I12, T5).

Their removal waits for no broken file, so it's read from what was built, even a registry with
mistakes in it. Only who could be break-glass has to be known, and there a mistake keeps someone in:
every account a break-glass handle names is one, retired or named so twice, and while one names no
account, any suspended one could be that owner's, so nobody is barred.
"""

from treepos.framework.built import Built
from treepos.kinds.account.spec import AccountSpec
from treepos.kinds.organization.host import HOST
from treepos.kinds.organization.people import PEOPLE
from treepos.kinds.organization.spec import OrganizationSpec
from treepos.kinds.organization.suspended import suspended


def barred(org: Built) -> frozenset[int]:
    spec: OrganizationSpec = org.placed.spec
    unknown, glass = set(map(str, spec.break_glass)), set[int]()
    people = org.child(PEOPLE)
    for child in () if people is None else people.children:
        account: AccountSpec = child.built.placed.spec
        names = {str(child.built.placed.handle), *account.aliases}
        if account.host == HOST and names & set(spec.break_glass):
            unknown -= names
            glass.add(account.id)
    return frozenset() if unknown else suspended(org) - glass
