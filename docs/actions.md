# Running treepos in GitHub Actions

A runner repo runs treepos from two workflows of its own, copied from the templates in the treepos
package, [`src/treepos/templates`](../src/treepos/templates):

- **The pointer**, `.github/workflows/treepos.yml`, from
  [`pointer.yml`](../src/treepos/templates/pointer.yml): when to run, such as on a merge to the
  top file's folder, on a schedule and by hand; which treepos version; which environment holds
  the credential's keys; and whether to apply.
- **`build.yml`**, `.github/workflows/build.yml`, from
  [`build.yml`](../src/treepos/templates/build.yml): the run's settings, and the jobs, which
  install that treepos version from PyPI, plan, and apply the plan when `apply` is on.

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
4. In `build.yml`, fill in [the run's settings](#the-runs-settings), and put the org in the top
   file, `.treepos/base.yaml`, the file its steps name.
5. Adjust the rest of the pointer: its triggers, the environment's name, and `apply`, which stays
   `false` until plans are trusted.

## The run's settings

A run is given its settings, as options of `treepos` or the environment variables beside them; a
flag wins over its variable, and `plan` is given the top file too, which holds the org. `build.yml`
sets the variables in its `env`, so every job reads the same ones, and names the top file in the
step that plans and the key's place in each step that runs treepos. Each is reviewed config in the
runner repo, changed by a pull request like the workflows themselves.

| Setting | Flag | Variable |
|---|---|---|
| The tree's ID, which every mark names: a fresh UUID, never changed while the tree's marks stand | `--tree-id` | `TREEPOS_TREE_ID` |
| The credential: `fine_grained_pat` or `app_installation` | `--credential` | `TREEPOS_CREDENTIAL` |
| The App an `app_installation` signs in as, and its installation, by their IDs | `--app-id`, `--installation-id` | `TREEPOS_APP_ID`, `TREEPOS_INSTALLATION_ID` |
| Where each key is: `env:<VAR>`, the variable holding it, repeated and tried in order | `--token`, or `--app-key` for an App | None: `build.yml` names each in the step |

A plan against live GitHub signs in with these alone, before it reads any file, then reads the
tree once, from the top file down. The template signs in with `fine_grained_pat`. For an App, set
`TREEPOS_CREDENTIAL: app_installation`, `TREEPOS_APP_ID` and `TREEPOS_INSTALLATION_ID` in its
`env`, and in each step that runs treepos give
`--app-key env:TREEPOS_APP_KEY`, with `TREEPOS_APP_KEY: ${{ secrets.TREEPOS_APP_KEY }}` in the
step's `env`, in place of the token's.

To rotate a key, add the new one second, `--token env:TREEPOS_TOKEN_NEXT`, with its secret in the
step's `env` beside the first: it's used only if the first stops signing in. Once a run has used
it, move it first, then remove and revoke the old one. A key's variable that's unset or empty,
as an environment secret that isn't there leaves it, stops the run rather than being skipped.

## Which treepos runs

The pointer's `version` is the treepos that runs, from PyPI, and the first line of each job's log
and the job summary name it. To upgrade, change `version` and `dependencies-as-of` together, to
the new release's. A release whose notes say it changes the jobs also needs that change made to
your `build.yml`. PyPI can take a few minutes to list a release it has just taken, so a run started
straight after one is uploaded may not find it; run it again.

## The credential

The credential the run's settings give is what a run signs in as: a fine-grained personal access
token (`fine_grained_pat`), as the account its first working token belongs to, or a GitHub App
installation (`app_installation`). The plan names that account, and apply signs in as it or
refuses the plan.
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
a ref's file is `ref_unreadable`, or `ref_repo_missing` if its repo can't be seen; and a write
GitHub refuses is an `apply_error`. Where GitHub says which permissions a refused call needs, the
finding says so too, by GitHub's own names: "(the call needs contents=read)".

## The environment

Every job runs in the environment the pointer names, which holds the credential's keys as
environment secrets: `TREEPOS_TOKEN`, as `build.yml` names it, or each name you give it there,
which has to be one GitHub stores: letters, digits and `_`, not starting with a digit or
`GITHUB_`. In the runner repo's **Settings → Environments**, make it, add each key as a secret,
and limit it to the `main` branch, so only what's merged can reach the keys. `build.yml` hands
each key to the one step that runs treepos, in the variable of the same name.

Whoever can write to the runner repo can change its workflows and the run's settings, so keep that
to the org's owners. An org whose `base_permission` is `write` or `admin` gives it to every member:
it's the org's choice, so a plan warns of it, `base_permission_grants_runner_repo_write`, and goes on.

## What a run does

1. **Plan**, in the environment, signed in with the runner's credential. The runner repo
   is never removed, since `build.yml` passes its ID, and the plan records the workflow run. The
   plan is kept as the run's `treepos-plan` artifact, even when planning fails, so its findings can
   be read.
2. **Apply**, when `apply` is on and the plan has an operation to apply: the plan the first job
   made, never a new one. A plan whose errors only hold nodes, or refuse a change, such as an
   org setting the credential can't read, still applies the rest: the plan job fails, and its
   summary says so.

Each job's summary lists what it planned or applied, and each finding. GitHub shows none of a
summary over 1 MiB, which a plan of many thousands of operations can reach; the plan artifact
holds every operation, and the log every finding.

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
does, in a step with no secrets, and give the credential's keys, each in the variable its
`--token` or `--app-key` names, only to the step that runs it.

If you write your own, keep what `build.yml` keeps: one run at a time, every job that signs in in
the credential's environment, and apply only to the plan the same run made.
