"""A credential as a run signs in with it: what it signs in as, and its keys' secrets, in order."""

from tests.support.runner import app, pat
from tests.support.walk import built_ok

from treepos.kinds.credential.sign_in import signs_in_as
from treepos.ports.sign_in import AppInstallation, FineGrainedPat


def test_a_fine_grained_pat_signs_in_as_its_account_with_its_keys_secrets_in_order() -> None:
    signs_in, secrets = signs_in_as(built_ok(pat("bot", "FIRST", "SECOND")))
    assert (signs_in, list(secrets)) == (FineGrainedPat("bot"), ["FIRST", "SECOND"])


def test_an_app_signs_in_as_its_installation_found_on_the_org_unless_it_names_one() -> None:
    signs_in, secrets = signs_in_as(built_ok(app(123, "APP_KEY")))
    assert (signs_in, list(secrets)) == (AppInstallation(123), ["APP_KEY"])
    named, _ = signs_in_as(built_ok(app(123, "APP_KEY", installation_id=9)))
    assert named == AppInstallation(123, 9)
