"""What every reader and writer of an org's repos keeps: GitHub's rules for repos.

A test marked `unverified` states a rule research doesn't record from GitHub's docs, to confirm
against a sandbox org; the rest are rules research records.
"""

from collections.abc import Iterable, Mapping
from dataclasses import replace

import pytest

from tests.contracts.settling import Settles
from treepos.core.paths import NodePath
from treepos.framework.run import Run
from treepos.github.repository.marks import Marks
from treepos.github.repository.model import Repo, managed
from treepos.github.repository.operations import (
    ArchiveRepo,
    CreateRepo,
    RepoOperation,
    RestoreRepo,
    SetMarks,
    UpdateRepo,
)
from treepos.github.repository.owner import ORG as ORG_OWNED
from treepos.github.repository.owner import PendingOwner, RepoOwner
from treepos.github.repository.provider import ProviderSettings
from treepos.github.repository.settings import value
from treepos.github.values.marks import REMOVED as REMOVED_STATUS
from treepos.ports.github import Reader, ReadError, Writer, WriteRefused

ORG = "acme"
TREE = "1"  # the ID of the tree whose marks a contract's repos carry
MARKS = Marks(TREE, ORG_OWNED, "api")


def tree_manages(repo: Repo) -> bool:
    """Whether `repo` is read in full: the tree a contract's repos are marked for manages it."""
    return managed(repo, Run(TREE, NodePath()))


REMOVED = replace(MARKS, status=REMOVED_STATUS)

PRIVATE = Repo("api", marks=MARKS)
PUBLIC = Repo("api", "public", marks=MARKS)  # so a wiki and auto-merge can be on, on GitHub Free
EACH: tuple[tuple[Repo, Mapping[str, object]], ...] = (
    (PRIVATE, {"visibility": "public"}),
    (PUBLIC, {"visibility": "private"}),
    (PRIVATE, {"topics": ("config",)}),
    (Repo("api", topics=("config",), marks=MARKS), {"topics": ()}),
    (PUBLIC, {"description": "the API"}),
    (PUBLIC, {"homepage": "https://acme.test"}),
    (PUBLIC, {"has_issues": False}),
    (PUBLIC, {"has_projects": False}),
    (PUBLIC, {"has_wiki": False}),
    (PUBLIC, {"has_pull_requests": False}),
    (PUBLIC, {"pull_request_creation_policy": "collaborators_only"}),
    (PUBLIC, {"is_template": True}),
    (PUBLIC, {"allow_squash_merge": False}),
    (PUBLIC, {"allow_merge_commit": False}),
    (PUBLIC, {"allow_rebase_merge": False}),
    (PUBLIC, {"allow_auto_merge": True}),
    (PUBLIC, {"allow_update_branch": True}),
    (PUBLIC, {"delete_branch_on_merge": True}),
    (PUBLIC, {"squash_merge_commit_title": "PR_TITLE", "squash_merge_commit_message": "PR_BODY"}),
    (PUBLIC, {"merge_commit_title": "PR_TITLE", "merge_commit_message": "PR_BODY"}),
    (PUBLIC, {"web_commit_signoff_required": True}),
)
"""A change to each setting, from a repo GitHub gives another value of it, or to those it sets
only together."""
NOT_IN_EACH = {
    "name": "changed in a test of its own, as the repo is then found by another",
    "allow_forking": "changed in the sandbox's tests, as its org has to allow it first",
}


class ReposContract(Settles):
    org = ORG  # the org it's run in: a sandbox's run sets its own

    def make(
        self, repos: Iterable[Repo], *, marked: bool = True
    ) -> tuple[Reader[Repo], Writer[RepoOperation]]:
        """A reader, reading in full the repos `TREE` manages (`tree_manages`), and a writer,
        over org `self.org`, holding exactly these repos, and defining treepos's custom
        properties if `marked`."""
        raise NotImplementedError

    def by_name(self, reader: Reader[Repo]) -> dict[str, Repo]:
        return {repo.name: repo for repo in reader.read(self.org).values()}

    def test_a_repo_is_made_with_its_settings_and_marks_and_given_an_id(self) -> None:
        reader, writer = self.make([])
        writer.run(self.org, CreateRepo(Repo("api", "public", ("config",), marks=MARKS)))

        def shows() -> None:
            made = self.by_name(reader)["api"]
            assert (made.visibility, made.topics, made.marks, made.archived) == (
                "public",
                ("config",),
                MARKS,
                False,
            )
            assert made.id is not None

        self.settled(shows)

    def test_a_repo_made_in_the_same_run_owns_one_marked_with_its_id(self) -> None:
        reader, writer = self.make([Repo("docs")])
        writer.run(self.org, CreateRepo(Repo("api", marks=MARKS)))
        owned = Marks(TREE, PendingOwner("api"), "web")
        writer.run(self.org, CreateRepo(Repo("web", marks=owned)))
        writer.run(self.org, SetMarks("docs", replace(owned, handle="docs"), expect={}))

        def shows() -> None:
            repos = self.by_name(reader)
            made = repos["api"].id
            assert made is not None
            owner = RepoOwner(made)
            assert repos["web"].marks == Marks(TREE, owner, "web")
            assert repos["docs"].marks == Marks(TREE, owner, "docs")

        self.settled(shows)

    def test_each_repo_is_read_under_its_name_whatever_its_marks(self) -> None:
        other = Marks("2", ORG_OWNED, "web")
        reader, _ = self.make([Repo("api", marks=MARKS), Repo("web", marks=other), Repo("Docs")])

        def shows() -> None:
            live = reader.read(self.org)
            assert set(live) == {"api", "web", "docs"}

        self.settled(shows)

    def test_an_org_that_cant_be_read_is_a_read_error_never_an_org_with_no_repos(self) -> None:
        reader, _ = self.make([])
        with pytest.raises(ReadError):
            reader.read("no-such-org")

    @pytest.mark.parametrize(
        "name",
        ["api", "API"],
        ids=["the same", "another case"],
    )
    def test_a_name_names_one_repo_as_github_compares_names(self, name: str) -> None:
        _, writer = self.make([Repo("api")])
        with pytest.raises(WriteRefused):
            writer.run(self.org, CreateRepo(Repo(name)))

    def test_a_rename_keeps_the_repo_and_its_id(self) -> None:
        reader, writer = self.make([Repo("api")])
        before: list[int | None] = []
        self.settled(lambda: before.append(self.by_name(reader)["api"].id))
        writer.run(self.org, UpdateRepo("api", changes={"name": "platform-api"}, expect={}))

        def shows() -> None:
            assert self.by_name(reader)["platform-api"].id == before[-1]

        self.settled(shows)

    def test_a_repos_visibility_and_topics_are_changed(self) -> None:
        reader, writer = self.make([Repo("api")])
        writer.run(
            self.org,
            UpdateRepo("api", changes={"visibility": "public", "topics": ["x"]}, expect={}),
        )

        def shows() -> None:
            repo = self.by_name(reader)["api"]
            assert (repo.visibility, repo.topics) == ("public", ("x",))

        self.settled(shows)

    @pytest.mark.parametrize(
        ("repo", "changes"),
        EACH,
        ids=[", ".join(f"{name} to {to}" for name, to in each.items()) for _, each in EACH],
    )
    def test_each_setting_is_changed_by_itself(
        self, repo: Repo, changes: Mapping[str, object]
    ) -> None:
        reader, writer = self.make([repo])

        def reads() -> dict[str, object]:
            live = self.by_name(reader)["api"]
            return {name: value(live, name) for name in changes}

        def differs() -> None:
            before = reads()
            assert not [name for name in changes if before[name] == changes[name]]

        self.settled(differs)  # else the change would show without being made
        writer.run(self.org, UpdateRepo("api", changes=changes, expect={}))

        def shows() -> None:
            assert reads() == changes

        self.settled(shows)

    def test_a_repo_is_marked_anew_where_the_org_defines_the_marks(self) -> None:
        reader, writer = self.make([Repo("api")])
        writer.run(self.org, SetMarks("api", MARKS, expect={}))

        def shows() -> None:
            assert self.by_name(reader)["api"].marks == MARKS

        self.settled(shows)

    def test_an_archived_repo_is_marked_as_its_archive_says_and_kept(self) -> None:
        reader, writer = self.make([Repo("api", marks=MARKS)])
        writer.run(self.org, ArchiveRepo("api", REMOVED, expect={}))

        def shows() -> None:
            repo = self.by_name(reader)["api"]
            assert (repo.archived, repo.marks) == (True, REMOVED)

        self.settled(shows)

    def test_an_archived_repo_is_still_marked_anew(self) -> None:
        reader, writer = self.make([Repo("api", archived=True)])
        writer.run(self.org, SetMarks("api", REMOVED, expect={}))

        def shows() -> None:
            assert self.by_name(reader)["api"].marks == REMOVED

        self.settled(shows)

    def test_a_restored_repo_is_unarchived_and_writable_again(self) -> None:
        reader, writer = self.make([Repo("api", archived=True, marks=REMOVED)])
        writer.run(self.org, RestoreRepo("api", expect={}))
        writer.run(self.org, UpdateRepo("api", changes={"visibility": "public"}, expect={}))

        def shows() -> None:
            repo = self.by_name(reader)["api"]
            assert (repo.archived, repo.visibility) == (False, "public")

        self.settled(shows)

    def test_an_archived_repo_is_read_only(self) -> None:
        _, writer = self.make([Repo("api", archived=True)])
        with pytest.raises(WriteRefused):
            writer.run(self.org, UpdateRepo("api", changes={"visibility": "public"}, expect={}))

    @pytest.mark.parametrize(
        "operation",
        [
            UpdateRepo("api", changes={"visibility": "public"}, expect={}),
            SetMarks("api", MARKS, expect={}),
            ArchiveRepo("api", REMOVED, expect={}),
            RestoreRepo("api", expect={}),
        ],
        ids=["update", "set marks", "archive", "restore"],
    )
    def test_a_write_to_a_repo_that_isnt_there_is_refused(self, operation: RepoOperation) -> None:
        _, writer = self.make([])
        with pytest.raises(WriteRefused):
            writer.run(self.org, operation)

    def test_a_repo_is_made_with_its_provider_settings(self) -> None:
        reader, writer = self.make([])
        wanted = ProviderSettings(has_issues=False, delete_branch_on_merge=True)
        writer.run(self.org, CreateRepo(Repo("api", marks=MARKS, provider=wanted)))

        def shows() -> None:
            made = self.by_name(reader)["api"].provider
            assert (made.has_issues, made.delete_branch_on_merge) == (False, True)

        self.settled(shows)

    def test_a_repos_provider_settings_are_changed_and_read_back_where_the_tree_marks_it(
        self,
    ) -> None:
        reader, writer = self.make([Repo("api", marks=MARKS)])
        changes = {"has_wiki": False, "allow_squash_merge": False, "description": "the API"}
        writer.run(self.org, UpdateRepo("api", changes=changes, expect={}))

        def shows() -> None:
            read = self.by_name(reader)["api"].provider
            assert (read.has_wiki, read.allow_squash_merge, read.description) == (
                False,
                False,
                "the API",
            )

        self.settled(shows)

    @pytest.mark.unverified  # seen in the sandbox's listing, which research doesn't record yet
    def test_a_repo_the_tree_doesnt_mark_is_read_with_only_what_the_orgs_listing_holds(
        self,
    ) -> None:
        reader, writer = self.make([Repo("api")])
        changes = {"has_wiki": False, "allow_squash_merge": False}
        writer.run(self.org, UpdateRepo("api", changes=changes, expect={}))

        def shows() -> None:
            read = self.by_name(reader)["api"].provider
            assert (read.has_wiki, read.allow_squash_merge) == (False, None)

        self.settled(shows)

    def test_a_repo_with_no_description_or_homepage_reads_them_as_empty(self) -> None:
        reader, _ = self.make([Repo("api", marks=MARKS)])

        def shows() -> None:
            read = self.by_name(reader)["api"].provider
            assert (read.description, read.homepage) == ("", "")

        self.settled(shows)

    def test_a_commit_message_without_its_title_is_refused(self) -> None:
        _, writer = self.make([Repo("api", marks=MARKS)])
        with pytest.raises(WriteRefused):
            writer.run(
                self.org, UpdateRepo("api", changes={"merge_commit_message": "PR_BODY"}, expect={})
            )

    # The contract's org is on GitHub Free, as the sandbox's is.
    @pytest.mark.unverified  # seen in the sandbox on 2026-12-05, which research doesn't record yet
    def test_on_github_free_a_private_repos_wiki_or_auto_merge_turned_on_is_left_off(
        self,
    ) -> None:
        reader, writer = self.make([Repo("api", marks=MARKS)])
        # The description shows the write was taken, as a wiki left off looks the same before.
        changes = {"has_wiki": True, "allow_auto_merge": True, "description": "the API"}
        writer.run(self.org, UpdateRepo("api", changes=changes, expect={}))

        def shows() -> None:
            read = self.by_name(reader)["api"].provider
            assert read.description == "the API"
            assert (read.has_wiki, read.allow_auto_merge) == (False, False)

        self.settled(shows)

    @pytest.mark.unverified  # as an update is, which the sandbox showed; a creation, not yet
    def test_on_github_free_a_private_repo_is_made_without_a_wiki_or_auto_merge(self) -> None:
        reader, writer = self.make([])
        wanted = ProviderSettings(has_wiki=True, allow_auto_merge=True, description="the API")
        writer.run(self.org, CreateRepo(Repo("api", marks=MARKS, provider=wanted)))

        def shows() -> None:
            read = self.by_name(reader)["api"].provider
            assert read.description == "the API"  # the repo as made, not as GitHub made it at first
            assert (read.has_wiki, read.allow_auto_merge) == (False, False)

        self.settled(shows)

    def test_a_public_repos_wiki_and_auto_merge_are_turned_on_even_on_github_free(self) -> None:
        reader, writer = self.make([Repo("api", "public", marks=MARKS)])
        changes = {"has_wiki": True, "allow_auto_merge": True}
        writer.run(self.org, UpdateRepo("api", changes=changes, expect={}))

        def shows() -> None:
            read = self.by_name(reader)["api"].provider
            assert (read.has_wiki, read.allow_auto_merge) == (True, True)

        self.settled(shows)
