# Setting up the repo on GitHub

What to configure on GitHub so that `main` changes only through a pull request whose checks
pass, as [git.md](git.md) says, a release publishes only from a version tag a maintainer pushed
and approved, as [releasing.md](releasing.md) says, and the nightly sandbox run has the org and
token it tests against. A repo admin does it once. Setting up
a clone is in [CONTRIBUTING.md](../../CONTRIBUTING.md#set-up).

The ruleset is a file, [`.github/rulesets/main.json`](../../.github/rulesets/main.json), so a
change to it is reviewed like code. GitHub doesn't read that file itself: after a change lands,
apply it with the command in [step 2](#2-protect-main).

## Before you start

- **Rulesets on a private repo need a paid plan** (Pro, Team or Enterprise). On GitHub Free
  they apply to public repos only, so a private repo on Free has the hooks and CI, and nothing
  on GitHub enforces them.
- **`gh`, signed in as an admin of the repo** (`gh auth login`). Run the commands from a clone:
  `gh` fills `{owner}/{repo}` in from its remote.

## 1. Allow only squash merging

A pull request lands as one commit, titled with the pull request's title and with the branch's
commit messages as its body, so rebase and merge commits are off. Updating a branch and
deleting it after the merge are on.

```sh
gh api -X PATCH 'repos/{owner}/{repo}' \
  -F allow_squash_merge=true -F allow_rebase_merge=false -F allow_merge_commit=false \
  -f squash_merge_commit_title=PR_TITLE -f squash_merge_commit_message=COMMIT_MESSAGES \
  -F allow_update_branch=true -F delete_branch_on_merge=true
```

In the browser it's **Settings → General → Pull Requests**.

## 2. Protect main

Create the ruleset from the file:

```sh
gh api -X POST 'repos/{owner}/{repo}/rulesets' --input .github/rulesets/main.json
```

To apply a change to the file later, replace the ruleset with it:

```sh
id=$(gh api 'repos/{owner}/{repo}/rulesets' --jq '.[] | select(.name == "main") | .id')
gh api -X PUT "repos/{owner}/{repo}/rulesets/$id" --input .github/rulesets/main.json
```

In the browser it's **Settings → Rules → Rulesets → New ruleset → Import a ruleset**.

| Rule | Why |
|---|---|
| Restrict deletions, block force pushes | `main`'s history never changes |
| Require linear history | No merge commits on `main` |
| Require a pull request, with no approvals and squash as the only merge method | Every change goes through CI. Approvals aren't required, and a pull request lands as one commit |
| Require the `ci` check, on a branch that's up to date | `ci` is the last job in [ci.yml](../../.github/workflows/ci.yml), and passes only when every other job did, so the ruleset never lists the matrix. Up to date means it holds the latest `main`, so what CI tested is what lands |

Nobody can bypass the ruleset. An admin who needs to change `main` another way changes the
ruleset, which is on the record.

## 3. Keep Actions read-only

In **Settings → Actions → General → Workflow permissions**, choose *Read repository contents
and packages permissions*. The workflow asks for `contents: read` itself, and this makes it the
default for any workflow that forgets to.

## 4. Turn on Dependabot's security updates

Dependabot alerts on a dependency with a known vulnerability, and opens a pull request that fixes
it. Its weekly version updates are set in [`.github/dependabot.yml`](../../.github/dependabot.yml),
which GitHub reads itself.

```sh
gh api -X PUT 'repos/{owner}/{repo}/vulnerability-alerts'
gh api -X PUT 'repos/{owner}/{repo}/automated-security-fixes'
```

In the browser it's the repo's security settings, under *Dependabot*.

## 5. Make the release environments

[release.yml](../../.github/workflows/release.yml) publishes from two environments, `testpypi`
and `pypi`, the names PyPI's trusted publishers hold it to. Each deploys only from a `v*` tag,
and `pypi` waits for its reviewer's approval: these commands make whoever runs them the
reviewer, and more can be added in the settings. Self-review is allowed while one maintainer
approves their own release; turn on `prevent_self_review` once there are two. On GitHub Free,
environments need a public repo.

```sh
me=$(gh api user --jq .id)
gh api -X PUT 'repos/{owner}/{repo}/environments/pypi' --input - <<EOF
{"prevent_self_review": false, "reviewers": [{"type": "User", "id": $me}],
 "deployment_branch_policy": {"protected_branches": false, "custom_branch_policies": true}}
EOF
gh api -X PUT 'repos/{owner}/{repo}/environments/testpypi' --input - <<'EOF'
{"deployment_branch_policy": {"protected_branches": false, "custom_branch_policies": true}}
EOF
for env in pypi testpypi; do
  gh api -X POST "repos/{owner}/{repo}/environments/$env/deployment-branch-policies" \
    -f name='v*' -f type=tag
done
```

In the browser it's **Settings → Environments**: *Required reviewers* on `pypi`, and on each,
*Deployment branches and tags* set to the tag pattern `v*`.

## 6. Protect release tags

A version tag starts a release, so only organization owners may create, move or delete a `v*`
tag, as [`.github/rulesets/release-tags.json`](../../.github/rulesets/release-tags.json) says. It
covers every `v*` tag, more than the workflow's version patterns, so no tag that might start a
release is left open. Unlike `main`'s ruleset, owners bypass this one: that's how they release.

```sh
gh api -X POST 'repos/{owner}/{repo}/rulesets' --input .github/rulesets/release-tags.json
```

To apply a change to the file later, replace the ruleset with it:

```sh
id=$(gh api 'repos/{owner}/{repo}/rulesets' --jq '.[] | select(.name == "release-tags") | .id')
gh api -X PUT "repos/{owner}/{repo}/rulesets/$id" --input .github/rulesets/release-tags.json
```

## 7. Make the sandbox environment

[github-api-sandbox-tests.yml](../../.github/workflows/github-api-sandbox-tests.yml) runs the
sandbox tests nightly and by hand, in the environment `sandbox-ci-testing`, against a GitHub org
made for nothing else, which every run may wipe: never an org anyone uses, nor one a runner runs in.
The environment deploys only from `main`, and holds three values:

- `TREEPOS_SANDBOX_ORG`, a variable: the org's name.
- `TREEPOS_SANDBOX_TOKEN`, a secret: a fine-grained personal access token whose resource owner is
  that org, with access to all its repositories and the permissions
  [actions.md](../actions.md#the-credential) lists, but *Contents* read and write, since a test
  writes a file. The tests read the token's account, so it's a person's token, not an App's. Note
  when it expires: the run fails from then until it's replaced.
- `TREEPOS_SANDBOX_MEMBER_TOKEN`, a secret: a token of a spare machine account, which the member
  tests invite, add to teams and remove, and which accepts its own invitations. A classic token,
  with only `write:org` and `repo:invite`: an invitee can't make a fine-grained token for an org it
  hasn't joined. Such a token reaches every org the account is in, so the account belongs to no
  org but the sandbox's. Where the org requires two-factor authentication, the account has it
  too, or it can't join. GitHub lets an org's owners send 50 invitations a day (500 once the org is
  a month old, or on a paid plan), and a run sends about a dozen, as the tests keep the account's
  membership where they can, so four runs in a day can reach the limit.

In **Settings → Environments**, make `sandbox-ci-testing`, set *Deployment branches and tags* to
the branch `main`, and add the variable and the secrets.

## Merging a pull request

Once `ci` passes, choose **Squash and merge**, and keep the title GitHub offers: it's the pull
request's title, which CI has checked. A pull request Dependabot opens is the exception, as
[git.md](git.md#pull-requests) says: change its title to the commit message form first, such as
`build(deps): bump pydantic to 2.13`. Read what it changes before merging: this repo merges
nothing Dependabot opens by itself, so the dependency code that reaches the runner's credential
has a person's review.
