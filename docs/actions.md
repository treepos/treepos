# Running treepos in GitHub Actions

A runner repo runs treepos from a short workflow of its own, the pointer, which calls the
reusable workflow this repo ships, [`build.yml`](../.github/workflows/build.yml). The pointer says
when to run, such as on a merge to the runner file's folder, on a schedule and by hand; `build.yml`
plans, and applies the plan when you turn `apply` on. The pointer pins `build.yml` by one commit
SHA of this repo, and `build.yml` runs the action, [`action.yml`](../action.yml), from that same
commit, so the workflow, the action and the code always match.

## The pointer

`.github/workflows/treepos.yml` in the runner repo:

```yaml
name: treepos
on:
  push:
    branches: [main]
    paths: [".treepos/**"]
  schedule:
    - cron: "7,37 * * * *"
  workflow_dispatch: {}
jobs:
  run:
    uses: treepos/treepos/.github/workflows/build.yml@<sha>
    secrets: inherit  # without it, every secret reaches the jobs empty
    with:
      environment: treepos  # the environment holding the credential's keys
      apply: false          # plan only; true once plans are trusted
```

`build.yml` takes `environment`, `apply` and `runner`, the runner file, which is
`.treepos/runner.yaml` unless you say otherwise.

## Which treepos runs

The pointer's pin is the code that runs: `build.yml` runs the action by GitHub's self-repository
reference, `uses: $/`, which resolves to the commit `build.yml` itself was called at. A run says
which commit that is: the first line of the action's log, the job summary, and the result's
`engine`, which names it. It needs github.com, since GitHub Enterprise Server has no
self-repository reference.

## The environment

Every job runs in the environment the pointer names, which holds the credential's keys as
environment secrets, named as the runner file's `runner_secret/environment_secret`s name them. In
the runner repo's **Settings → Environments**, make it, add each key as a secret, and limit it to
the `main` branch, so only what's merged can reach the keys.

## What a run does

1. **Plan**, in the environment, signed in with the runner object's credential. The runner repo
   is never removed, since the action passes its ID, and the plan records the workflow run. The
   plan is kept as the run's `treepos-plan` artifact, even when planning fails, so its findings can
   be read.
2. **Apply**, when `apply` is on and the plan has an operation to apply: the plan the first job
   made, never a new one. A plan with errors that only hold nodes still applies the rest.

Runs never overlap: a second run waits for the first. `build.yml` takes the concurrency group
`treepos`, so give no other workflow in the runner repo that name.

## Writing your own workflow

The action runs one command, with the flags a runner needs; anything else you need around it,
such as another trigger or a notification, is yours to add:

```yaml
- uses: treepos/treepos@<sha>
  with:
    run: plan  # or apply
    secrets: ${{ toJSON(secrets) }}  # the job's secrets, which the keys are read from; only treepos sees them
```

If you write your own, keep what `build.yml` keeps: one run at a time, every job that signs in in
the credential's environment, and apply only to the plan the same run made.
