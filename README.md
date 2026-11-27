# treepos

**treepos manages a GitHub organization declaratively, as a tree.** Each object holds the ones
below it: an organization holds repos, and a repo's config can declare more repos and teams. Any
branch of the tree can be handed to the team that owns it, who can hand part of theirs on in
turn. A **runner** repo reads the tree from files in GitHub and makes GitHub match it.

> **Status: pre-alpha.** This repository is the `treepos` command-line tool. So far it plans an
> org's teams, against a live-state file rather than live GitHub, and changes nothing.

## Try it

From a runner repo, whose `.treepos/runner.yaml` refs the org's file:

```sh
uv run treepos plan --live-state github.yaml --out -
```

`github.yaml` is the starting state of an in-memory GitHub, in the form
[live_state.py](src/treepos/adapters/memory_github/live_state.py) reads. The plan goes to `--out`,
and findings to stderr.

## Why

GitHub can't limit a permission to a name prefix, and creating a repo needs a permission that
reaches every repo in the org. treepos makes delegation real: a parent wraps the part it hands
over in a **policy** that says what may be written below and what values must satisfy. treepos
checks every write against every policy above it before anything changes.

## Contributing

[CONTRIBUTING.md](CONTRIBUTING.md) has the setup, the rules and the checks.

## License

[Apache-2.0](LICENSE).
