# Running treepos in GitHub Actions

A runner repo runs treepos from two workflows of its own, copied from the templates in the treepos
package, [`src/treepos/templates`](../src/treepos/templates):

- **The pointer**, `.github/workflows/treepos.yml`, from
  [`pointer.yml`](../src/treepos/templates/pointer.yml): when to run, such as on a merge to the
  runner file's folder, on a schedule and by hand; which treepos version; which environment holds
  the credential's keys; and whether to apply.
- **`build.yml`**, `.github/workflows/build.yml`, from
  [`build.yml`](../src/treepos/templates/build.yml): the jobs, which install that treepos version
  from PyPI, plan, and apply the plan when `apply` is on.

The pointer calls `build.yml` in the same repo with `secrets: inherit`, which hands each job its
environment's secrets. They're copies in the runner repo, not a workflow called from this one,
because `secrets: inherit` passes nothing to a workflow in another organization.

## Setting it up

`treepos init` will write both files. Until it does:

1. Copy `pointer.yml` to `.github/workflows/treepos.yml`, and `build.yml` to
   `.github/workflows/build.yml`, in the runner repo.
2. In the pointer, set `version` to the treepos release to run, such as `0.0.1`, and
   `dependencies-as-of` to the time that release was uploaded to PyPI. Its dependencies are then
   installed as they stood then, the set it was released with, however long the runner runs it.
   This prints a release's upload time:

   ```sh
   curl -s https://pypi.org/pypi/treepos/0.0.1/json \
     | jq -r '.urls[].upload_time_iso_8601' | sort | tail -1
   ```

3. Make the [credential](#the-credential) and the [environment](#the-environment).
4. Adjust the rest of the pointer: its triggers, the environment's name, and `apply`, which stays
   `false` until plans are trusted. `build.yml` also takes `runner`, the runner file, which is
   `.treepos/runner.yaml` unless you say otherwise.

## Which treepos runs

The pointer's `version` is the treepos that runs, from PyPI, and the first line of each job's log
and the job summary name it. To upgrade, change `version` and `dependencies-as-of` together, to
the new release's. A release whose notes say it changes the jobs also needs that change made to
your `build.yml`. PyPI can take a few minutes to list a release it has just taken, so a run started
straight after one is uploaded may not find it; run it again.

## The credential

The runner file's `credential` is what a run signs in as: a fine-grained personal access token
(`credential/fine_grained_pat`) or a GitHub App installation (`credential/app_installation`).
Either needs access to **all the org's repositories**, so it can read and mark every one,
including the runner repo and the repos treepos makes, and these permissions. A token's resource
owner is the org, and its account an owner of the org, since a token can do no more than its
account can. The table is what a sandbox run proved for a token; an App's permissions go by the
same names, though no run has tried one yet.

| Permission | Access | What treepos does with it |
|---|---|---|
| Organization: Administration | Read and write | Reads and sets the org's settings, such as its base permission and who may create repos |
| Organization: Members | Read and write | Reads and sets the org's members, their invitations and its teams |
| Organization: Custom properties | Admin | Defines the properties that mark each repo as the tree's |
| Repository: Administration | Read and write | Makes, updates and archives repos |
| Repository: Custom properties | Read and write | Writes each repo's marks |
| Repository: Contents | Read | Reads a ref's file, branch and commits in another repo |
| Repository: Metadata | Read | Lists repos; GitHub grants it with any other |

A permission left out never makes a blind write: what the credential can't read is a finding, and
nothing that needs it is planned. An org setting it can't read is `setting_unread`; a whole kind of
object it can't read, such as the repos or the members, is `live_unreadable`, which holds the tree;
a ref's file is `ref_unreadable`, or `ref_repo_missing` if its repo is in the tree's org; and a
write GitHub refuses is an `apply_error`.

## The environment

Every job runs in the environment the pointer names, which holds the credential's keys as
environment secrets, named as the runner file's `runner_secret/environment_secret`s name them, so
each name has to be one GitHub stores: letters, digits and `_`, not starting with a digit. In
the runner repo's **Settings → Environments**, make it, add each key as a secret, and limit it to
the `main` branch, so only what's merged can reach the keys.

## What a run does

1. **Plan**, in the environment, signed in with the runner object's credential. The runner repo
   is never removed, since `build.yml` passes its ID, and the plan records the workflow run. The
   plan is kept as the run's `treepos-plan` artifact, even when planning fails, so its findings can
   be read.
2. **Apply**, when `apply` is on and the plan has an operation to apply: the plan the first job
   made, never a new one. A plan whose errors only hold nodes, or refuse a change, such as an
   org setting the credential can't read, still applies the rest: the plan job fails, and its
   summary says so.

Runs never overlap: a second run waits for the first. `build.yml` takes the concurrency group
`treepos`, so give no other workflow in the runner repo that name.

## Securing your runner repo

Whoever can reach the credential's keys controls everything the credential can change, so the
runner repo is the one to guard most closely. The templates follow these practices; treepos doesn't
check them yet, and how you set the repo up is your call.

- **Keep the keys in environment secrets**, in the environment the pointer names, limited to
  `main`. A repository or organization secret can be read by any workflow on any branch, so anyone
  who can push a branch could take the credential.
- **Declare the runner repo in the tree**, so its settings are config treepos applies and
  corrects, not set once and left; one no node declares is kept, with a warning. A declared repo is
  private unless its config says `visibility`, and on GitHub Free a private repo has no
  environments, so there a runner repo that keeps its keys in one is declared `public`.
- **Give Write on the runner repo only to people you'd trust with the credential**, and protect
  `main`, so a change to its workflows is reviewed before it runs.
- **Let no other workflow on `main` name the credential's environment**, and run none on
  `pull_request_target`, `workflow_run` or `issue_comment`, which run with `main`'s secrets for
  events other people can start.
- **Pin every action in the treepos jobs by full commit SHA**, and add no others to them: an
  action runs in the same job as the keys.
- **Don't let administrators bypass the environment's protection rules**: turn off *Allow
  administrators to bypass configured protection rules* on it.

## Writing your own workflow

`build.yml` only installs treepos and runs its commands, with the flags a runner needs; anything
else you need around it, such as another trigger or a notification, is yours to add. In a workflow
of your own, install treepos as [`build.yml`](../src/treepos/templates/build.yml)'s install step
does, in a step with no secrets, and give the job's secrets, as `TREEPOS_SECRETS`, only to the step
that runs it.

If you write your own, keep what `build.yml` keeps: one run at a time, every job that signs in in
the credential's environment, and apply only to the plan the same run made.
