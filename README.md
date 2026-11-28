# treepos

**treepos manages a GitHub organization declaratively, as a tree.** Each object holds the ones
below it: an organization holds repos, and a repo's config can declare more repos and teams. Any
branch of the tree can be handed to the team that owns it, who can hand part of theirs on in
turn. A **runner** repo reads the tree from files in GitHub and makes GitHub match it.

> **Status: pre-alpha.** This repository is the `treepos` command-line tool. So far it plans an
> org's teams, members and team members, its repos, and the custom properties that mark them,
> against live GitHub or a live-state file, and applies a plan to either. A tree read through refs
> from local folders is a preview, never applied to GitHub, until refs are read from GitHub.

## Try it

From a runner repo, whose `.treepos/runner.yaml` refs the org's file:

```sh
uv run treepos plan --live-state github.yaml
uv run treepos apply --live-state github.yaml
uv run treepos plan --live-state github.yaml --out -    # checks there's nothing left to plan
```

`github.yaml` is the state of an in-memory GitHub, in the form
[live_state.py](src/treepos/adapters/memory_github/live_state.py) reads. `plan` writes the plan to
`treepos-plan.json`, and `apply` applies it to the same file, rewriting it to the state it
leaves; any comments in it are lost. Results go to `--out`, and findings to stderr. Config is the
whole org: a repo the tree doesn't declare is archived and marked removed, never deleted, but for
the runner repo, which the file names as `runner_repo: owner/name`. Its ID is the tree's identity,
which the marks carry; against live GitHub, every plan needs it, from `--runner-repo-id` or
`--runner-repo owner/name`, or it stops.

To plan against live GitHub instead, leave out `--live-state`: the run signs in with the runner
object's `credential`, a `credential/fine_grained_pat` or a `credential/app_installation`, whose
keys it reads from the environment variables their secrets name. Or name where a raw token that
can read the org is, never the token itself: `--credential env:GITHUB_TOKEN`, `file:<path>`,
`stdin` or `gh`, for `gh auth token`. A plan read with a raw token is a preview, so it's never applied.

To apply to live GitHub, leave out `--live-state` there too: `apply` signs in with the runner
object's `credential`, never a raw token, and needs `--runner-repo-id` or `--runner-repo`. It
applies only a plan that isn't a preview: one planned with the runner's credential, from a tree
written in the runner file, as its top read through no ref from a local folder.

## Why

GitHub can't limit a permission to a name prefix, and creating a repo needs a permission that
reaches every repo in the org. treepos makes delegation real: a parent wraps the part it hands
over in a **policy** that says what may be written below and what values must satisfy. treepos
checks every write against every policy above it before anything changes.

## Contributing

[CONTRIBUTING.md](CONTRIBUTING.md) has the setup, the rules and the checks.

## License

[Apache-2.0](LICENSE).
