# treepos

**treepos manages a GitHub organization declaratively, as a tree.** Each object holds the ones
below it: an organization holds repos, and a repo's config can declare more repos and teams. Any
branch of the tree can be handed to the team that owns it, who can hand part of theirs on in
turn. A **runner** repo reads the tree from files in GitHub and makes GitHub match it.

> **Status: pre-alpha.** This repository is the `treepos` command-line tool. So far it plans an
> org's settings, teams, members and team members, its repos, and the custom properties that mark
> them, against live GitHub or a live-state file, and applies a plan to either. Its files are read
> from the top file's folder, and refs into other repos from GitHub, once a run signs in to it, a
> pinned commit only where it's on a branch of its repo. Who can read and write what those refs
> bring in isn't checked yet.

> **Warning: config is the whole org.** A plan archives every repo the tree doesn't declare and
> marks it removed, never deleting it. The one repo it spares is the runner repo, and only when
> `--runner-repo-id` gives its ID, as the runner's workflow always does. Try it on a live-state file
> or a test org before a real one.

## Install

```sh
uv tool install treepos  # or: pipx install treepos
```

It needs Python 3.14 or later, which `uv` fetches if it's missing.

## Try it

From a runner repo, whose top file, `.treepos/base.yaml` by convention, holds the org, given the
tree's ID, which every mark names, by `--tree-id` or `TREEPOS_TREE_ID`:

```sh
export TREEPOS_TREE_ID=4f1c2e9a-0b7d-4e7a-9c2e-1d3b5a6f8e21
treepos plan .treepos/base.yaml --live-state github.yaml
treepos apply --live-state github.yaml
treepos plan .treepos/base.yaml --live-state github.yaml --out -  # nothing left
```

`github.yaml` is the state of an in-memory GitHub, in the form
[live_state.py](https://github.com/treepos/treepos/blob/main/src/treepos/adapters/memory_github/live_state.py)
reads. `plan` writes the plan to `treepos-plan.json`, and `apply` applies it to the org it names in
the same file, rewriting it to the state it leaves; any comments in it are lost. Results go to
`--out`, and findings to stderr. Without `--runner-repo-id`, a warning says no repo is spared, and a
runner repo no node declares is kept with a warning to declare it.

To plan against live GitHub instead, leave out `--live-state` and give a credential: the
runner's, `fine_grained_pat` or `app_installation`, given as
[docs/actions.md](docs/actions.md#the-runs-settings) says, each key named by the environment
variable it's in, never given itself. Or name where a raw token that can read the org is, never
the token itself: `--credential env:GITHUB_TOKEN`, `file:<path>`, `stdin` or `gh`, for `gh auth
token`. A plan read with a raw token is a preview, so it's never applied.

```sh
treepos plan .treepos/base.yaml --credential fine_grained_pat --account acme-treepos \
  --token env:TREEPOS_TOKEN
```

To apply to live GitHub, leave out `--live-state` there too: `apply` signs in with the runner's
credential, given the same way, never a raw token. It applies only a plan that isn't a preview: one
planned with the runner's credential, by the tree `--tree-id` names, to the org it names, reading
nothing of the tree. `plan` reads the top file and the files beside it from disk.

Each command exits `0` when it ran with no error, as warnings don't count; `1` when it ran with
errors, so what they held or refused isn't planned or applied and the rest is; and `2` when it
couldn't run: bad arguments, an input or plan it refuses, an error that stops a plan, or a result
it can't write.

To keep a team's settings in its own repo, which takes three steps for a new one:
[docs/team-files.md](https://github.com/treepos/treepos/blob/main/docs/team-files.md).

What a run does with each change to a repo's entry, such as a new name or a move to another file:
[docs/changes.md](https://github.com/treepos/treepos/blob/main/docs/changes.md).

How to get someone out of the org at once, even while a file is broken:
[docs/suspending.md](https://github.com/treepos/treepos/blob/main/docs/suspending.md).

To run it as a runner, in a runner repo's GitHub Actions:
[docs/actions.md](https://github.com/treepos/treepos/blob/main/docs/actions.md).

## Why

GitHub can't limit a permission to a name prefix, and creating a repo needs a permission that
reaches every repo in the org. treepos makes delegation real: a parent wraps the part it hands
over in a **policy** that says what may be written below and what values must satisfy. treepos
checks every write against every policy above it before anything changes.

## Contributing

[CONTRIBUTING.md](https://github.com/treepos/treepos/blob/main/CONTRIBUTING.md) has the setup, the
rules and the checks.

## License

[Apache-2.0](https://github.com/treepos/treepos/blob/main/LICENSE).
