# Contributing

Thanks for helping build treepos. This page is the short version. Each link has the detail.

## Set up

You need [uv](https://docs.astral.sh/uv/) and Git. uv installs the right Python for you. Agents
also follow [AGENTS.md](AGENTS.md), setting up the repo on GitHub is
[docs/contributing/github-setup.md](docs/contributing/github-setup.md), and making a release is
[docs/contributing/releasing.md](docs/contributing/releasing.md).

```sh
uv sync                      # create .venv from uv.lock
uv run pre-commit install    # git hooks: lint on commit, message check, tests before push
uv run pytest                # the test suite
```

## The rules

The principles behind them, for code and docs alike, are in
[docs/contributing/principles.md](docs/contributing/principles.md). Where no rule covers a case,
do what they would decide.

- **Tests come first.** Write the failing test, make it pass, then tidy up. Policy checks are the
  only thing that enforces delegation, so their tests are the product. Where tests go, how ports
  are faked and how a test reads: [docs/contributing/testing.md](docs/contributing/testing.md).
- **Branches, commits and PRs follow one convention**, and the hooks check it:
  `feat/short-name` branches and `feat(scope): description` commits
  ([docs/contributing/git.md](docs/contributing/git.md)).
- **Many small files over a few large ones.** A file holds only what changes together, and each
  kind gets a package of its own. An addition that would change for another reason than what's
  there goes in a new file
  ([single responsibility](docs/contributing/principles.md#solid-and-dry)).
- **The layers point down**: each imports only from those below it, and import-linter fails the
  build on an import that points the wrong way ([docs/architecture.md](docs/architecture.md)).
- **pyright runs in strict mode** and ruff lints and formats. Both run in the hooks and in CI.
- **Docs change with the code.** If a change alters something `docs/` describes, the same PR
  updates it.

## Checks, all in one place

The checks are defined once, in [.pre-commit-config.yaml](.pre-commit-config.yaml). Locally they run
as git hooks, and [CI](.github/workflows/ci.yml) runs the same file. To run them all by hand:

```sh
uv run pre-commit run --all-files                         # ruff, the lockfile
uv run pre-commit run --all-files --hook-stage pre-push   # pyright, import-linter, pytest
```

One check runs only in CI and at a release: [test_package.sh](scripts/test_package.sh), which installs
the built package and plans a case with it.
