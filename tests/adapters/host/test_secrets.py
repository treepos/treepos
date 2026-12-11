"""The host's secrets: the job's, its environment, standard input, files and gh's login, never
quoting one."""

import os
import subprocess
from pathlib import Path

import pytest

from treepos.adapters.host.secrets import HostSecrets
from treepos.ports.secrets import SecretUnreadable

TOKEN = "ghp_0123456789abcdef"  # shaped as a token is, to show it's never echoed
WHERE = "the token file"


def gh_says(out: str, *, code: int = 0) -> object:
    def run(args: list[str], **_: object) -> subprocess.CompletedProcess[str]:
        assert args == ["gh", "auth", "token"]
        return subprocess.CompletedProcess(args, code, stdout=out, stderr="not logged in")

    return run


def gh_missing(args: list[str], **_: object) -> subprocess.CompletedProcess[str]:
    raise FileNotFoundError(2, "No such file or directory", "gh")


def private(path: Path, text: str | bytes) -> Path:
    if isinstance(text, bytes):
        path.write_bytes(text)
    else:
        path.write_text(text, encoding="utf-8")
    path.chmod(0o600)
    return path


def read(path: Path, tmp_path: Path) -> str:
    return HostSecrets().file(path, repo=tmp_path / "repo", where=WHERE)


def refused(path: Path, tmp_path: Path) -> str:
    """What reading the file at `path` says, which never holds the token."""
    with pytest.raises(SecretUnreadable) as raised:
        read(path, tmp_path)
    message = str(raised.value)
    assert TOKEN not in message
    assert raised.value.__cause__ is None
    return message


def test_the_hosts_repr_quotes_none_of_its_secrets() -> None:
    environ = {"TREEPOS_SECRETS": f'{{"KEY": "{TOKEN}"}}', "OTHER": TOKEN}
    assert TOKEN not in repr(HostSecrets(environ=environ))


def test_a_secret_is_the_jobs_variable_of_its_name() -> None:
    assert HostSecrets(environ={"KEY": "k-1"}).secret("KEY") == "k-1"
    assert HostSecrets(environ={}).secret("KEY") is None


def test_in_actions_a_secret_is_read_from_the_jobs_treepos_secrets() -> None:
    environ = {"TREEPOS_SECRETS": '{"KEY": "k-1", "github_token": "t"}', "KEY": "not this"}
    assert HostSecrets(environ=environ).secret("KEY") == "k-1"


def test_a_secret_not_in_treepos_secrets_is_read_from_its_own_variable() -> None:
    assert HostSecrets(environ={"TREEPOS_SECRETS": "{}", "KEY": "k-1"}).secret("KEY") == "k-1"


@pytest.mark.parametrize(
    "secrets", ["{not json", '["k-1"]', '{"KEY": 7}'], ids=["not JSON", "a list", "a number"]
)
def test_treepos_secrets_that_isnt_an_object_of_strings_cant_be_read(secrets: str) -> None:
    with pytest.raises(SecretUnreadable, match="TREEPOS_SECRETS") as raised:
        HostSecrets(environ={"TREEPOS_SECRETS": secrets, "KEY": "k-1"}).secret("KEY")
    assert raised.value.__cause__ is None


def test_a_variable_is_the_environments() -> None:
    assert HostSecrets(environ={"T": "t"}).variable("T") == "t"
    assert HostSecrets(environ={}).variable("T") is None


def test_a_file_holds_its_text(tmp_path: Path) -> None:
    assert read(private(tmp_path / "token", TOKEN), tmp_path) == TOKEN


def test_a_file_is_found_from_the_working_directory(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    private(tmp_path / "token", TOKEN)
    monkeypatch.chdir(tmp_path)
    assert read(Path("token"), tmp_path) == TOKEN


def test_a_file_in_the_repos_working_copy_is_refused(tmp_path: Path) -> None:
    (tmp_path / "repo").mkdir()
    path = private(tmp_path / "repo" / "token", TOKEN)
    assert "inside the repo" in refused(path, tmp_path)


def test_a_link_in_the_repo_to_a_file_outside_it_is_the_file_it_reaches(tmp_path: Path) -> None:
    (tmp_path / "repo").mkdir()
    link = tmp_path / "repo" / "token"
    try:
        link.symlink_to(private(tmp_path / "token", TOKEN))
    except OSError as error:  # Windows makes one only with developer mode or admin rights
        pytest.skip(f"this system can't make a symlink: {error}")
    assert read(link, tmp_path) == TOKEN


@pytest.mark.skipif(os.name == "nt", reason="Windows files have no group or world bits to check")
@pytest.mark.parametrize("mode", [0o644, 0o620], ids=["read", "write"])
def test_a_file_others_may_read_or_write_is_refused(tmp_path: Path, mode: int) -> None:
    path = tmp_path / "token"
    path.write_text(TOKEN, encoding="utf-8")
    path.chmod(mode)
    assert "others may read or write" in refused(path, tmp_path)


def test_a_file_that_isnt_utf8_cant_be_read(tmp_path: Path) -> None:
    path = private(tmp_path / "token", b"\xff\xfe")
    assert "isn't UTF-8" in refused(path, tmp_path)


@pytest.mark.parametrize(
    ("run", "says"),
    [
        (gh_says("", code=1), "gh auth token failed: not logged in"),
        (gh_missing, "gh auth token couldn't run"),
    ],
    ids=["not logged in", "not installed"],
)
def test_gh_without_a_token_cant_give_one(run: object, says: str) -> None:
    with pytest.raises(SecretUnreadable, match=says):
        HostSecrets(run=run).gh_token()  # type: ignore[arg-type]


def test_ghs_login_gives_its_token() -> None:
    assert HostSecrets(run=gh_says(f"{TOKEN}\n")).gh_token() == f"{TOKEN}\n"  # type: ignore[arg-type]
