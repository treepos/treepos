"""What's told of an org's pairing: the settings it declares that the account couldn't see."""

from tests.support.repo import RUN

from treepos.core.codes import Code
from treepos.github.organization.model import Org
from treepos.github.organization.notice import notice
from treepos.github.organization.provider import OrgProviderSettings


def test_each_declared_setting_the_account_couldnt_see_is_one_error_naming_them() -> None:
    desired = Org(default_repository_permission="none", provider=OrgProviderSettings(company="A"))
    [told] = notice(desired, Org(provider=OrgProviderSettings(blog="")), (), RUN)
    assert (told.code, dict(told.params)) == (
        Code.SETTING_UNREAD,
        {"type": "org", "settings": "default_repository_permission, company"},
    )


def test_an_org_whose_declared_settings_were_all_read_tells_nothing() -> None:
    desired = Org(default_repository_permission="none")
    assert notice(desired, Org(default_repository_permission="read"), (), RUN) == ()
    assert notice(desired, None, (), RUN) == ()
