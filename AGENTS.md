# Agent instructions

Before changing any file, read [CONTRIBUTING.md](CONTRIBUTING.md) and the pages it links for the
part you're changing, and follow them. The principles behind them are in
[docs/contributing/principles.md](docs/contributing/principles.md). This file only adds what's
particular to working as an agent, and never repeats those rules.

## How to work

- **Work on a branch**, named as [git.md](docs/contributing/git.md#branches) says, never on
  `main`. Before you create or switch one, run `git status`: changes you didn't make mean
  another session is working in this tree. Leave them alone, and do your work in a
  [worktree](https://git-scm.com/docs/git-worktree) instead.
- **Commit as you go**, as [git.md](docs/contributing/git.md#commit-messages) says, each reviewed
  first ([below](#review-before-every-commit)). A doc the change makes false is fixed in the same
  commit.
- **Never merge a pull request.** The user merges every one.
- **Push, open a pull request or change anything on GitHub only when the user asks**, with one
  standing exception: once a branch's work is committed and reviewed and its checks pass, push
  it and open a pull request, titled as [git.md](docs/contributing/git.md#pull-requests) says.
  Watch its `ci` check (`gh pr checks --watch`), fix and push again if it fails, and tell the
  user once it passes.
- **Read only what you need.** Start a doc at its lead paragraph, and stop once you have what you
  came for.
- **You can't make the sandbox run a change to the boundary with GitHub needs**
  ([testing.md](docs/contributing/testing.md#ports-fakes-and-contract-tests)): you hold no token
  for it, so ask the user to make it, and put its result under *How it's tested* in the pull
  request.
- **Before you finish a turn that changed files, run the checks**
  ([CONTRIBUTING.md](CONTRIBUTING.md#checks-all-in-one-place)) and fix what they report. Never
  skip a hook or commit with `--no-verify`.

## Review before every commit

Before each commit, have a reviewer with a fresh context check the staged change: a separate,
cheaper model (in Claude Code, a Sonnet subagent). Skip it only for a purely mechanical commit,
such as formatting, a typo, or a generated file whose source didn't change. The commits of one
piece of work can share a review, held before the first of them is made. The reviewer only
reads: it installs, downloads and writes nothing, and reads a dependency's code from `.venv`.

Give the reviewer `git diff --staged`, each file the diff touches,
[CONTRIBUTING.md](CONTRIBUTING.md), [principles.md](docs/contributing/principles.md), the
contributing pages for the part it changes, and this brief:

> Review this staged change to a repo whose rules are in CONTRIBUTING.md and the pages it links.
> Report only specific concerns, each naming the file, the line and the rule or principle at
> stake: a mistake or a case it mishandles; a fact, rule or value stated in a second place; a doc
> the change made false; a docstring or comment that breaks docs/contributing/comments.md; a
> commit that isn't one logical change; a decision that should have gone to the user. Don't
> restyle code or rewrite prose. If you have no concerns, say so.

Apply or reject each concern as you judge best, then commit. At the end of the turn, tell the
user what the reviewer raised, what you applied, and what you rejected and why.

The review covers only decisions you're already allowed to make. It never replaces asking the
user: where [the user decides](#what-the-user-decides), or you're unsure, ask them, whatever the
reviewer says.

## What the user decides

When unsure, ask, and don't guess. Put several decisions to the user together, each with its
options and your recommendation first. These are always the user's call:

- A change to the conventions, the checks, CI or the GitHub setup.
- Anything that reaches outside this clone: a push, a pull request, a GitHub setting, but for
  the finished branch's push and pull request ([above](#how-to-work)).
