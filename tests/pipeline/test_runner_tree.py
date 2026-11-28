"""The runner's tree, and whether any of it below the runner file was read through a ref from the
runner file's folder, which makes a result a preview."""

from pathlib import Path

from treepos.pipeline.runner_folder import runner_folder
from treepos.pipeline.runner_tree import compile_runner, read_from_folders

CASES = Path(__file__).parent.parent / "cases"
ORG = (
    "{kind: organization, version: 0.1.0, handle: acme, spec: {github: {login: acme,"
    " owners: [will], members: [will]}, break_glass: [will], people: {kind: people,"
    " version: 0.1.0, handle: acme-people, spec: {accounts: [{kind: account, version: 0.1.0,"
    " handle: will, spec: {host: github.com, id: 1}}]}}%s}}"
)
RUNNER = "kind: runner\nversion: 0.1.0\nhandle: acme-runner\nspec:\n  tree: '812044'\n  top: %s\n"


def read_locally(runner: Path) -> bool:
    folder = runner_folder(runner)
    top = compile_runner(folder).top
    assert top is not None
    return read_from_folders(top, folder.file)


def written(tmp: Path, top: str, **files: str) -> Path:
    treepos = tmp / "acme-runner" / ".treepos"
    treepos.mkdir(parents=True)
    (treepos / "runner.yaml").write_text(RUNNER % top, encoding="utf-8")
    for name, text in files.items():
        (treepos / name).write_text(text, encoding="utf-8")
    return treepos / "runner.yaml"


def test_a_tree_written_in_the_runner_file_reads_nothing_from_its_folder(tmp_path: Path) -> None:
    assert not read_locally(written(tmp_path, ORG % ""))


def test_a_top_through_a_ref_is_read_from_the_folder() -> None:
    runner = CASES / "teams" / "remove-undeclared" / "repos" / "acme" / "acme-runner"
    assert read_locally(runner / ".treepos" / "runner.yaml")


def test_a_ref_anywhere_below_an_inline_top_is_read_from_the_folder(tmp_path: Path) -> None:
    team = "{kind: ref/file, version: 0.1.0, handle: devs, spec: {file: devs.yaml}}"
    devs = "kind: team\nversion: 0.1.0\nhandle: devs\nspec: {github: {name: devs}}\n"
    runner = written(tmp_path, ORG % f", teams: [{team}]", **{"devs.yaml": devs})
    assert read_locally(runner)
