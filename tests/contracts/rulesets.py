"""What every reader and writer of a repo's branch rulesets keeps: GitHub's rules for them. It
names arbitrary rulesets, never treepos's: which a repo should have, and whether the ones it has
are those, are the object type's.

Each test runs in an org with one public repo, `api`, that the tree manages.

A test marked `unverified` states a rule research doesn't record from GitHub's docs, to confirm
against a sandbox org; the rest are rules research records.
"""

from collections.abc import Iterable
from dataclasses import replace

import pytest

from tests.contracts.settling import Settles
from treepos.core.json import JSON
from treepos.github.ruleset.model import Ruleset
from treepos.github.ruleset.operations import (
    CreateRuleset,
    DeleteRuleset,
    RulesetOperation,
    UpdateRuleset,
)
from treepos.ports.github import Reader, ReadError, Writer, WriteRefused

ORG = "acme"
REPO = "api"
MAIN = Ruleset(
    REPO,
    "main",
    ("refs/heads/main",),
    {
        "pull_request": {
            "required_approving_review_count": 1,
            "dismiss_stale_reviews_on_push": True,
            "require_last_push_approval": False,
            "required_review_thread_resolution": False,
            "require_code_owner_review": False,
            "allowed_merge_methods": ["squash"],
        },
        "required_status_checks": {
            "strict_required_status_checks_policy": True,
            "do_not_enforce_on_create": False,
            "required_status_checks": [{"context": "ci"}],
        },
        "deletion": {},
        "non_fast_forward": {},
    },
)
RELEASES = Ruleset(REPO, "releases", ("refs/heads/release/*",), {"deletion": {}})
DEFAULT = Ruleset(REPO, "default", ("~DEFAULT_BRANCH",), {"required_linear_history": {}})


ADMIN: JSON = {"actor_id": 1, "actor_type": "OrganizationAdmin", "bypass_mode": "always"}
TAMPERED = replace(MAIN, bypass=(ADMIN,), enforcement="disabled", exclude=("refs/heads/main",))
"""MAIN, as someone might change it by hand: with a bypass actor, not enforced, leaving main out."""


def created(ruleset: Ruleset) -> CreateRuleset:
    return CreateRuleset(ruleset.repo, ruleset.name, ruleset.include, ruleset.rules)


def as_body(ruleset: Ruleset) -> dict[str, JSON]:
    """`ruleset`, as a body GitHub takes, with all it has: how a test makes one by hand."""
    refs: JSON = {"include": list(ruleset.include), "exclude": list(ruleset.exclude)}
    return {
        "name": ruleset.name,
        "target": "branch",
        "enforcement": ruleset.enforcement,
        "bypass_actors": list(ruleset.bypass),
        "conditions": {"ref_name": refs},
        "rules": [{"type": kind, "parameters": dict(p)} for kind, p in ruleset.rules.items()],
    }


class RulesetsContract(Settles):
    org = ORG  # the org it's run in: a sandbox's run sets its own

    def make(self, rulesets: Iterable[Ruleset]) -> tuple[Reader[Ruleset], Writer[RulesetOperation]]:
        """A reader and a writer over org `self.org`, whose repo `api` has these rulesets, each
        with all it has, as if made by hand."""
        raise NotImplementedError

    def test_a_repo_with_none_reads_as_having_none(self) -> None:
        reader, _ = self.make([])
        self.settled(lambda: self._reads(reader, []))

    def test_a_repo_reads_each_ruleset_exactly_as_written_enforced_with_no_bypass(self) -> None:
        reader, _ = self.make([MAIN, RELEASES, DEFAULT])
        self.settled(lambda: self._reads(reader, [MAIN, RELEASES, DEFAULT]))

    @pytest.mark.unverified
    def test_a_ruleset_with_no_rules_is_made(self) -> None:
        reader, writer = self.make([])
        writer.run(self.org, created(replace(RELEASES, rules={})))
        self.settled(lambda: self._reads(reader, [replace(RELEASES, rules={})]))

    @pytest.mark.unverified
    def test_linear_history_is_taken_with_merge_commits_allowed(self) -> None:
        reader, writer = self.make([])
        both = replace(MAIN, rules={**MAIN.rules, "required_linear_history": {}})
        pull = {**MAIN.rules["pull_request"], "allowed_merge_methods": ["merge", "squash"]}
        both = replace(both, rules={**both.rules, "pull_request": pull})
        writer.run(self.org, created(both))
        self.settled(lambda: self._reads(reader, [both]))

    @pytest.mark.unverified
    def test_a_ruleset_is_read_with_its_bypass_actors_refs_left_out_and_enforcement(self) -> None:
        reader, _ = self.make([TAMPERED])

        def read() -> None:
            [found] = reader.read(self.org).values()
            assert (found.bypass, found.exclude, found.enforcement) == (
                (ADMIN,),
                ("refs/heads/main",),
                "disabled",
            )

        self.settled(read)

    def test_a_change_clears_bypass_actors_and_refs_left_out_and_enforces_it(self) -> None:
        reader, writer = self.make([TAMPERED])
        made = self._ids(reader)[MAIN.name]
        writer.run(self.org, UpdateRuleset(REPO, MAIN.name, made, MAIN.include, MAIN.rules))
        self.settled(lambda: self._reads(reader, [MAIN]))

    def test_an_org_that_cant_be_read_is_a_read_error(self) -> None:
        reader, _ = self.make([])
        with pytest.raises(ReadError):
            reader.read("no-such-org")

    def test_creating_one_gives_it_an_id(self) -> None:
        reader, writer = self.make([])
        writer.run(self.org, created(MAIN))

        def made() -> None:
            self._reads(reader, [MAIN])
            assert all(r.id is not None for r in reader.read(self.org).values())

        self.settled(made)

    def test_a_change_replaces_its_name_refs_and_rules_whole_keeping_its_id(self) -> None:
        reader, writer = self.make([MAIN])
        made = self._ids(reader)[MAIN.name]
        changed = replace(RELEASES, name="renamed")
        writer.run(self.org, UpdateRuleset(REPO, MAIN.name, made, changed.include, changed.rules))
        # the name is the operation's, so a second change renames it
        writer.run(self.org, UpdateRuleset(REPO, "renamed", made, changed.include, changed.rules))

        def replaced() -> None:
            self._reads(reader, [changed])
            assert self._ids(reader) == {"renamed": made}

        self.settled(replaced)

    def test_deleting_one_deletes_it_and_no_other(self) -> None:
        reader, writer = self.make([MAIN, RELEASES])
        writer.run(self.org, DeleteRuleset(REPO, MAIN.name, self._ids(reader)[MAIN.name]))
        self.settled(lambda: self._reads(reader, [RELEASES]))

    @pytest.mark.unverified
    def test_creating_one_named_as_another_in_the_repo_is_refused(self) -> None:
        reader, writer = self.make([MAIN])
        with pytest.raises(WriteRefused):
            writer.run(self.org, created(replace(RELEASES, name=MAIN.name)))
        self.settled(lambda: self._reads(reader, [MAIN]))

    def test_creating_one_on_a_repo_that_isnt_there_is_refused(self) -> None:
        reader, writer = self.make([])
        with pytest.raises(WriteRefused):
            writer.run(self.org, created(replace(MAIN, repo="no-such-repo")))
        self.settled(lambda: self._reads(reader, []))

    def test_changing_or_deleting_one_that_isnt_there_is_refused(self) -> None:
        reader, writer = self.make([MAIN])
        missing = self._ids(reader)[MAIN.name] + 1_000_000
        with pytest.raises(WriteRefused):
            writer.run(self.org, UpdateRuleset(REPO, "x", missing, MAIN.include, MAIN.rules))
        with pytest.raises(WriteRefused):
            writer.run(self.org, DeleteRuleset(REPO, "x", missing))
        self.settled(lambda: self._reads(reader, [MAIN]))

    def _ids(self, reader: Reader[Ruleset]) -> dict[str, int]:
        found: dict[str, int] = {}

        def listed() -> None:
            found.clear()
            found.update({r.name: r.id for r in reader.read(self.org).values() if r.id})
            assert found

        self.settled(listed)
        return found

    def _reads(self, reader: Reader[Ruleset], rulesets: Iterable[Ruleset]) -> None:
        """The repo has these rulesets and no other, each enforced with no bypass actors, and with
        its refs and rules, each with every parameter as written: GitHub may give one a parameter
        it wasn't sent (unverified)."""
        read = {r.name: r for r in reader.read(self.org).values()}
        wanted = {r.name: r for r in rulesets}
        assert set(read) == set(wanted)
        for name, ruleset in wanted.items():
            found = read[name]
            assert (found.repo, found.include, found.exclude, found.bypass, found.enforcement) == (
                ruleset.repo,
                ruleset.include,
                (),
                (),
                "active",
            )
            assert set(found.rules) == set(ruleset.rules)
            for kind, parameters in ruleset.rules.items():
                assert {k: found.rules[kind].get(k) for k in parameters} == parameters
