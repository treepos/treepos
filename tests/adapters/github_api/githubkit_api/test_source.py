"""Files, branches and comparisons in a repo."""

import base64

import httpx
import pytest
import respx
from tests.support.github_answers import (
    API,
    branch,
    comparison,
    contents,
    repository,
)
from tests.support.github_data import SHA
from tests.support.githubkit_client import quick_transport

from treepos.adapters.github_api.api.errors import ApiError
from treepos.adapters.github_api.api.source import FileData
from treepos.adapters.github_api.githubkit_api.source import SourceClient


@pytest.fixture
def api() -> SourceClient:
    return SourceClient(quick_transport())


@respx.mock
def test_a_file_is_read_at_its_ref_and_decoded(api: SourceClient) -> None:
    text = base64.b64encode(b"kind: team\n").decode()
    route = respx.get(f"{API}/repos/acme/org-tree/contents/teams/devs.yaml").mock(
        return_value=httpx.Response(
            200, json=contents("teams/devs.yaml", type="file", encoding="base64", content=text)
        )
    )
    assert api.file("acme", "org-tree", "teams/devs.yaml", ref="main") == FileData(
        "file", b"kind: team\n"
    )
    assert route.calls.last.request.url.params["ref"] == "main"


@respx.mock
def test_a_file_too_big_for_the_contents_api_comes_with_no_content(api: SourceClient) -> None:
    big = contents("big.yaml", type="file", encoding="none", content="")
    respx.get(f"{API}/repos/acme/org-tree/contents/big.yaml").mock(
        return_value=httpx.Response(200, json=big)
    )
    assert api.file("acme", "org-tree", "big.yaml", ref="main") == FileData("file", None)


@respx.mock
def test_a_folder_is_said_to_be_one_with_no_content(api: SourceClient) -> None:
    respx.get(f"{API}/repos/acme/org-tree/contents/teams").mock(
        return_value=httpx.Response(200, json=[contents("teams/devs.yaml", type="file")])
    )
    assert api.file("acme", "org-tree", "teams", ref="main") == FileData("dir", None)


@respx.mock
def test_a_link_is_said_to_be_one_with_no_content(api: SourceClient) -> None:
    respx.get(f"{API}/repos/acme/org-tree/contents/link.yaml").mock(
        return_value=httpx.Response(200, json=contents("link.yaml", type="symlink", target="x"))
    )
    assert api.file("acme", "org-tree", "link.yaml", ref="main") == FileData("symlink", None)


@respx.mock
def test_a_file_that_isnt_there_is_an_api_error_with_githubs_404(api: SourceClient) -> None:
    respx.get(f"{API}/repos/acme/org-tree/contents/gone.yaml").mock(
        return_value=httpx.Response(404, json={"message": "Not Found"})
    )
    with pytest.raises(ApiError) as raised:
        api.file("acme", "org-tree", "gone.yaml", ref="main")
    assert raised.value.status == 404


@respx.mock
def test_every_page_of_a_repos_branches_is_read_by_name(api: SourceClient) -> None:
    second = f"{API}/repositories/2/branches?per_page=100&page=2"
    respx.get(f"{API}/repos/acme/org-tree/branches", params={"page": "2"}).mock(
        return_value=httpx.Response(200, json=[branch("main")])
    )
    respx.get(f"{API}/repos/acme/org-tree/branches").mock(
        return_value=httpx.Response(
            200, json=[branch("dev")], headers={"link": f'<{second}>; rel="next"'}
        )
    )
    respx.get(second).mock(return_value=httpx.Response(200, json=[branch("main")]))
    assert api.branches("acme", "org-tree") == ["dev", "main"]


@respx.mock
def test_a_comparison_is_read_for_its_status(api: SourceClient) -> None:
    route = respx.get(f"{API}/repos/acme/org-tree/compare/main...{SHA}").mock(
        return_value=httpx.Response(200, json=comparison("behind"))
    )
    assert api.compare("acme", "org-tree", "main", SHA) == "behind"
    assert route.called


@respx.mock
@pytest.mark.parametrize(
    ("name", "escaped"),
    [("feat/x", "feat/x"), ("a#b", "a%23b"), ("c?d", "c%3Fd"), ("e%f", "e%25f")],
)
def test_a_branch_is_compared_by_its_name_escaped_but_for_its_slashes(
    api: SourceClient, name: str, escaped: str
) -> None:
    route = respx.get(url__regex=r".*/compare/.*").mock(
        return_value=httpx.Response(200, json=comparison("behind"))
    )
    api.compare("acme", "org-tree", name, "abc")
    path = route.calls.last.request.url.raw_path.decode().split("?")[0]
    assert path == f"/repos/acme/org-tree/compare/{escaped}...abc"


@respx.mock
def test_a_repos_default_branch_is_read_from_the_repo(api: SourceClient) -> None:
    respx.get(f"{API}/repos/acme/org-tree").mock(
        return_value=httpx.Response(200, json=repository(2, "org-tree", default_branch="trunk"))
    )
    assert api.default_branch("acme", "org-tree") == "trunk"
