"""What every reader and writer of an org's repos keeps: GitHub's rules for repos.

A test marked `unverified` states a rule research doesn't record from GitHub's docs, to confirm
against a sandbox org; the rest are rules research records.
"""

from collections.abc import Iterable

import pytest

from treepos.github.repository.marks import Marks
from treepos.github.repository.model import Repo
from treepos.github.repository.operations import (
    ArchiveRepo,
    CreateRepo,
    RepoOperation,
    RestoreRepo,
    SetMarks,
    UpdateRepo,
)
from treepos.ports.github import Reader, ReadError, Writer, WriteRefused

ORG = "acme"
MARKS = Marks(tree="1", node="1", handle="api")
REMOVED = Marks(tree="1", node="1", handle="api", status="removed")


class ReposContract:
    org = ORG  # the org it's run in: a sandbox's run sets its own

    def make(
        self, repos: Iterable[Repo], *, marked: bool = True
    ) -> tuple[Reader[Repo], Writer[RepoOperation]]:
        """A reader and a writer over org `self.org`, holding exactly these repos, and defining
        treepos's custom properties if `marked`."""
        raise NotImplementedError

    def by_name(self, reader: Reader[Repo]) -> dict[str, Repo]:
        return {repo.name: repo for repo in reader.read(self.org).values()}

    def test_a_repo_is_made_with_its_settings_and_marks_and_given_an_id(self) -> None:
        reader, writer = self.make([])
        writer.run(self.org, CreateRepo(Repo("api", "public", ("config",), marks=MARKS)))
        made = self.by_name(reader)["api"]
        assert (made.visibility, made.topics, made.marks, made.archived) == (
            "public",
            ("config",),
            MARKS,
            False,
        )
        assert made.id is not None

    def test_an_org_that_cant_be_read_is_a_read_error_never_an_org_with_no_repos(self) -> None:
        reader, _ = self.make([])
        with pytest.raises(ReadError):
            reader.read("no-such-org")

    def test_a_name_names_one_repo_as_github_compares_names(self) -> None:
        _, writer = self.make([Repo("api")])
        with pytest.raises(WriteRefused):
            writer.run(self.org, CreateRepo(Repo("API")))

    def test_a_rename_keeps_the_repo_and_its_id(self) -> None:
        reader, writer = self.make([Repo("api")])
        before = self.by_name(reader)["api"].id
        writer.run(self.org, UpdateRepo("api", changes={"name": "platform-api"}, expect={}))
        assert self.by_name(reader)["platform-api"].id == before

    def test_a_repos_visibility_and_topics_are_changed(self) -> None:
        reader, writer = self.make([Repo("api")])
        writer.run(
            self.org,
            UpdateRepo("api", changes={"visibility": "public", "topics": ["x"]}, expect={}),
        )
        repo = self.by_name(reader)["api"]
        assert (repo.visibility, repo.topics) == ("public", ("x",))

    def test_a_repo_is_marked_anew_where_the_org_defines_the_marks(self) -> None:
        reader, writer = self.make([Repo("api")])
        writer.run(self.org, SetMarks("api", MARKS, expect={}))
        assert self.by_name(reader)["api"].marks == MARKS

    def test_an_archived_repo_is_marked_as_its_archive_says_and_kept(self) -> None:
        reader, writer = self.make([Repo("api", marks=MARKS)])
        writer.run(self.org, ArchiveRepo("api", REMOVED, expect={}))
        repo = self.by_name(reader)["api"]
        assert (repo.archived, repo.marks) == (True, REMOVED)

    @pytest.mark.unverified
    def test_an_archived_repo_is_still_marked_anew(self) -> None:
        reader, writer = self.make([Repo("api", archived=True)])
        writer.run(self.org, SetMarks("api", REMOVED, expect={}))
        assert self.by_name(reader)["api"].marks == REMOVED

    def test_a_restored_repo_is_unarchived_and_writable_again(self) -> None:
        reader, writer = self.make([Repo("api", archived=True, marks=REMOVED)])
        writer.run(self.org, RestoreRepo("api", expect={}))
        writer.run(self.org, UpdateRepo("api", changes={"visibility": "public"}, expect={}))
        repo = self.by_name(reader)["api"]
        assert (repo.archived, repo.visibility) == (False, "public")

    @pytest.mark.unverified
    def test_an_archived_repo_is_read_only(self) -> None:
        _, writer = self.make([Repo("api", archived=True)])
        with pytest.raises(WriteRefused):
            writer.run(self.org, UpdateRepo("api", changes={"visibility": "public"}, expect={}))

    def test_a_write_to_a_repo_that_isnt_there_is_refused(self) -> None:
        _, writer = self.make([])
        for operation in (
            UpdateRepo("api", changes={"visibility": "public"}, expect={}),
            SetMarks("api", MARKS, expect={}),
            ArchiveRepo("api", REMOVED, expect={}),
            RestoreRepo("api", expect={}),
        ):
            with pytest.raises(WriteRefused):
                writer.run(self.org, operation)
