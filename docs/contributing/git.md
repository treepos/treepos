# Branches, commits and merging

There are three rules, and a hook checks each one so you don't have to remember them:

1. **Work on a short-lived branch** named `<type>/<short-description>`.
2. **Write each commit message as a [Conventional Commit](https://www.conventionalcommits.org/en/v1.0.0/)**: `<type>(<scope>): <description>`.
3. **Land on `main` through a pull request** whose checks pass. It's squash-merged, so its title
   becomes the commit on `main`. A ruleset enforces this on GitHub
   ([github-setup.md](github-setup.md)).

The types, and which branches are allowed, are defined in one place,
[`scripts/conventions.py`](../../scripts/conventions.py). The hooks and CI both run that script.

## Set up once

```sh
uv sync                      # the project's environment, from uv.lock
uv run pre-commit install    # the commit, commit-msg and pre-push hooks
```

Every hook runs a tool from the locked environment, so the hooks and CI always use the same
versions. To run every hook by hand: `uv run pre-commit run --all-files`, and add
`--hook-stage pre-push` for the slower ones.

## Types

The commit types are also the branch prefixes:

| Type | For |
|---|---|
| `feat` | A new capability for users of the CLI |
| `fix` | A bug fix |
| `docs` | Documentation only |
| `test` | Tests only |
| `refactor` | A change that neither fixes a bug nor adds a capability |
| `perf` | A change that makes something faster |
| `build` | Packaging, dependencies, the lockfile |
| `ci` | CI workflows and git hooks |
| `chore` | Anything else that ships nothing: tooling, housekeeping |
| `revert` | Undoes an earlier commit |

## Branches

- `main` is always releasable, and nobody pushes to it directly.
- A working branch is `<type>/<short-description>`, in lowercase words joined by hyphens:
  `feat/none-renderer`, `fix/ref-cycle-message`, `docs/bounds-format`. One more `/` is allowed
  to group work, as in `feat/m1/teams`.
- `release/<version>` branches are allowed for a release that needs one.
- Dependabot's branches, `dependabot/...`, are exempt, as its pull requests are
  ([below](#pull-requests)).
- Keep a branch to one change, and keep it short-lived. Bring it up to date with `main` by
  rebasing or with GitHub's *Update branch* button: it's squashed either way.

## Commit messages

```
feat(compile): hold a node whose ref can't be read

One ref that can't be fetched shouldn't stop the whole build: its node and everything below it
is held, and the rest of the tree still builds.

Refs: #42
```

- **The header** is `<type>(<scope>): <description>`, at most 72 characters, with no period at
  the end. Write the description in the imperative ("add", not "added").
- **The scope** is optional: the part of the code the commit touches, in lowercase words joined
  by hyphens. Scopes are the package's parts, plus `deps` and `docs`. The checker doesn't hold a
  fixed list, so a new part needs no change to it.
- **Breaking changes** get a `!` before the colon (`feat(model)!: …`) and a `BREAKING CHANGE:`
  footer that says what to do about them. A breaking change is one to config that
  [architecture.md](../architecture.md#how-a-kind-is-written) counts as breaking, or one that
  changes a format treepos writes (the result, plan or lock), a finding code or a command-line
  option.
- **The body** says why. The diff already says what.
- **Keep a branch's commits tidy**: one logical change each, with the tests that cover it. Their
  messages become the body of the commit on `main`, which is why CI checks them too.
- `fixup!` and `squash!` commits are fine while you work, and CI refuses them in a pull request,
  since their messages would land in that body, so squash them first:
  `git rebase -i --autosquash main`.

## Pull requests

- **Pull requests are squash-merged.** The title, a Conventional Commit header, becomes the
  commit's header on `main`, and the branch's commit messages become its body.
- **One pull request is one logical change**, since it lands as one commit, and it passes the
  checks as a whole.
- CI runs every hook on Linux and Windows, with each Python version that
  [ci.yml](../../.github/workflows/ci.yml) lists, tries the package as a release builds it
  ([test_package.sh](../../scripts/test_package.sh)), and checks the branch name,
  the PR title and every commit message. Its `ci` job passes only when all of them do, and it's
  the check `main` requires: [github-setup.md](github-setup.md) sets that up.
- **A pull request Dependabot opens skips those three checks**, known by its author, which no one
  else can be, never by its branch's name; every hook still runs. Whoever merges it gives it a
  title in the form above ([github-setup](github-setup.md#merging-a-pull-request)).
- [The PR template](../../.github/pull_request_template.md) holds the short checklist.

## Changing the conventions

Edit `TYPES` or the patterns in `scripts/conventions.py`, its tests in
`tests/scripts/test_conventions.py`, and this page. The hooks and CI pick up the change from the
script itself.
