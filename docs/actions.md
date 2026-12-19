# Running treepos in GitHub Actions

A runner repo runs treepos from two workflows of its own, copied from the templates in the treepos
package, [`src/treepos/templates`](../src/treepos/templates):

- **The pointer**, `.github/workflows/treepos.yml`, from
  [`pointer.yml`](../src/treepos/templates/pointer.yml): when to run: on a merge that changes the
  top file's folder or either workflow, on a schedule and by hand; which treepos version; [the run's
  settings](#the-runs-settings); which environment holds the credential's keys; and whether to
  apply.
- **The jobs file**, `.github/workflows/treepos-build.yml`, from
  [`treepos-build.yml`](../src/treepos/templates/treepos-build.yml): the jobs, which install that
  treepos version from PyPI, plan, and apply the plan when `apply` is on. It's the same in every
  runner repo, so it's copied unchanged: all that's the repo's own is in the pointer.

The pointer calls `treepos-build.yml` in the same repo with `secrets: inherit`, which hands each
job its environment's secrets. They're copies in the runner repo, not a workflow called from this
one, because `secrets: inherit` passes nothing to a workflow in another organization.

## Setting it up

`treepos init` will write both files. Until it does:

1. Copy `pointer.yml` to `.github/workflows/treepos.yml`, and `treepos-build.yml` to
   `.github/workflows/treepos-build.yml`, in the runner repo.
2. In the pointer, set `version` to the treepos release to run, such as `0.0.1`, and
   `dependencies-as-of` to the time that release was uploaded to PyPI. Its dependencies are then
   installed as they stood then, the set it was released with, however long the runner runs it.
   This prints a release's upload time:

   ```sh
   curl -s https://pypi.org/pypi/treepos/0.0.1/json \
     | jq -r '.urls[].upload_time_iso_8601' | sort | tail -1
   ```

3. Make the [credential](#the-credential) and the [environment](#the-environment).
4. In the pointer, give [the run's settings](#the-runs-settings), and put the org in the top
   file, `.treepos/base.yaml`, the file the jobs name.
5. Adjust the rest of the pointer: its triggers, the environment's name, and `apply`, which stays
   `false` until plans are trusted.

## The run's settings

A run is given its settings, as options of `treepos` or the environment variables beside them; a
flag wins over its variable, and a variable that's empty isn't given; `plan` is given the top
file too, which holds the org. In a runner repo the pointer gives the settings as inputs of
`treepos-build.yml`, which sets the variables from them, so every job reads the same ones, and
names the top file in the step that plans and the keys' places in each step that runs treepos.
Each is reviewed config in the runner repo, changed by a pull request like the workflows
themselves.

| Setting | Flag | Variable | Pointer input |
|---|---|---|---|
| The credential: `fine_grained_pat` or `app_installation` | `--credential` | `TREEPOS_CREDENTIAL` | `credential`, `fine_grained_pat` unless given |
| The App an `app_installation` signs in as, and its installation, by their IDs | `--app-id`, `--installation-id` | `TREEPOS_APP_ID`, `TREEPOS_INSTALLATION_ID` | `app-id`, `installation-id` |
| Where each key is: `env:<VAR>`, the variable holding it, repeated and tried in order | `--token`, or `--app-key` for an App | None | None: the jobs read `TREEPOS_TOKEN_NEXT` then `TREEPOS_TOKEN`, or `TREEPOS_APP_KEY_NEXT` then `TREEPOS_APP_KEY` |

A plan against live GitHub signs in with these alone, before it reads any file, then reads the
tree once, from the top file down. The jobs pass the places of both types' keys, a `_NEXT` key's
first, and only the credential's type's are read, so the other's secrets may be missing. A `_NEXT`
place is passed only when its secret is set, since a place the run is given but finds unset or
empty, as an environment secret that isn't there leaves it, stops the run rather than being
skipped. For an App, give the pointer `credential: app_installation`, and `app-id` and
`installation-id` quoted, as the inputs are text, and the environment the secret
`TREEPOS_APP_KEY`.

A run given more than one key says which signed in. When the first did, the run's findings say so
(`credential_key_signed_in`, info); when it didn't authenticate and a later key did, they warn
(`credential_key_unauthenticated`), naming that key by the variable it was read from, never its
text.

## Rotating a key

GitHub never shows a secret's value back, so the old key can't be moved aside: the new key is
added beside it, and tried first. Rotating a token or an App's private key is three steps, and
edits no file:

1. Set the new key as the environment secret `TREEPOS_TOKEN_NEXT` (`TREEPOS_APP_KEY_NEXT` for an
   App). The next run signs in with it; if it doesn't authenticate, the old key does, and the run
   warns with `credential_key_unauthenticated`.
2. Once a run reports it signed in with `TREEPOS_TOKEN_NEXT` (`credential_key_signed_in`, info,
   naming it), set `TREEPOS_TOKEN` to the new key and delete `TREEPOS_TOKEN_NEXT`.
3. Revoke the old key.

A new key that isn't a key at all, such as a private key that isn't a PEM file or a token with
spaces in it, stops the run at sign-in, without trying the old one: delete `_NEXT`, and run
again.

## Which treepos runs

The pointer's `version` is the treepos that runs, from PyPI, and the first line of each job's log
and the job summary name it. To upgrade, change `version` and `dependencies-as-of` together, to the
new release's. A release whose notes say it changes the jobs also needs its `treepos-build.yml`,
copied over yours whole, as your settings are in the pointer. PyPI can take a few minutes to list
a release it has just taken, so a run started straight after one is uploaded may not find it; run
it again.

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
| Repository: Administration | Read and write | Makes, updates and archives repos, and gives teams access to them |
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
environment secrets: `TREEPOS_TOKEN` for a token, or `TREEPOS_APP_KEY` for an App's private
key, and while one is [rotated](#rotating-a-key) `TREEPOS_TOKEN_NEXT` or `TREEPOS_APP_KEY_NEXT`
beside it: the four names `treepos-build.yml` reads. In the runner repo's **Settings →
Environments**, make it, add each key as a secret, and limit it to the `main` branch, so only
what's merged can reach the keys. `treepos-build.yml` hands the keys to the one step of each job
that runs treepos, each in the variable of the same name.

Whoever can write to the runner repo can change its workflows and the run's settings, so keep that
to the org's owners. An org whose `base_permission` is `write` or `admin` gives it to every member:
it's the org's choice, so a plan warns of it, `base_permission_grants_runner_repo_write`, and goes on.

## What a run does

1. **Plan**, in the environment, signed in with the runner's credential. The runner repo
   is never removed, since `treepos-build.yml` passes its ID, and the plan records the workflow
   run. The plan is kept as the run's `treepos-plan` artifact, even when planning fails, so its
   findings can be read.
2. **Apply**, when `apply` is on and the plan has an operation to apply: the plan the first job
   made, never a new one. A plan whose errors only hold nodes, or refuse a change, such as an
   org setting the credential can't read, still applies the rest: the plan job fails, and its
   summary says so.

Each job's summary lists what it planned or applied, and each finding. GitHub shows none of a
summary over 1 MiB, which a plan of many thousands of operations can reach; the plan artifact
holds every operation, and the log every finding.

Runs never overlap: a second run waits for the first. `treepos-build.yml` takes the concurrency
group `treepos`, so give no other workflow in the runner repo that name.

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

`treepos-build.yml` only installs treepos and runs its commands, with the flags a runner needs;
anything else you need around it, such as another trigger or a notification, is yours to add. In
a workflow of your own, install treepos as
[`treepos-build.yml`](../src/treepos/templates/treepos-build.yml)'s install step does, in a step
with no secrets, and give the credential's keys, each in the variable its `--token` or `--app-key`
names, only to the step that runs it. Pass a `_NEXT` key first, and only when its secret is set, as
`treepos-build.yml` does, so [rotating](#rotating-a-key) edits nothing.

If you write your own, keep what `treepos-build.yml` keeps: one run at a time, every job that signs
in in the credential's environment, and apply only to the plan the same run made.
