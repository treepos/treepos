# What each change to your repos does

This page is for whoever writes an org's files: what a run does when a repo's entry changes, and what
it does while another file is broken. Run `treepos plan` to see what a change would do before it's
applied.

## How treepos knows a repo

A repo's entry has a **handle**, its name in your files, and a **GitHub name**. Here `data` and `etl`
are handles, and `acme-etl` is a GitHub name:

```yaml
# org.yaml, the org's file
kind: organization
handle: acme
spec:
  # ...
  repositories:
    - kind: repository
      handle: data
      spec:
        github: {name: data}
        config: {kind: ref/file, handle: data, spec: {file: data.yaml}}
```

```yaml
# data.yaml, the file of the team data
kind: repository_config
handle: data
spec:
  repositories:
    - kind: repository
      handle: etl
      spec:
        github: {name: acme-etl}
```

A repo whose `config` field refs a file like this one is **a team's repo** on this page, and that file
is **the team's file**. The file where a repo's entry is written **owns** the repo: here the org's file
owns `data`, and data's file owns `acme-etl`.

treepos marks each repo on GitHub with its owner and its handle. The owner's mark is the GitHub ID of
the team's repo, which never changes, or `org` for the org's file. So a repo is still known by its
marks when its GitHub name changes, and by its GitHub name when its handle does.

## What each change does

Each change below is the only one made. Files that aren't mentioned are right, or one of them, another
team's, is **broken**: it has a mistake or can't be read, so what it declares isn't known. Nothing a
broken file owns is changed, a repo is never archived while any file is broken, and no repo changes
owner, since the broken file could still list it. What waits happens by itself in the first run after
the file is fixed.

Where a row below says a repo is left as it is, none of it changes: neither its settings nor its
branch rules nor its teams' access are made, changed or removed.

### Names

| What changes | What a run does | While another file is broken |
|---|---|---|
| You change a repo's handle | Updates its marks. Nothing else about it changes | The same |
| You change the handle of a team's repo | Updates its marks. Nothing the team's file owns changes | The same |
| You change a repo's GitHub name, with the old one in `previously` | Renames it | The same |
| You change a repo's GitHub name, without the old one in `previously` | Error, `name_changed`. The repo is left as it is | The same |
| Someone renames a repo on GitHub | Error, `name_changed`. The repo is left as it is | The same |
| You change both a repo's handle and its GitHub name, without `previously` | Makes a new repo and archives the old one, with the warning `repo_replaced` | Makes the new repo, with the same warning. The old one is archived later |
| You change the GitHub name of a team's repo, with the old one in `previously` | Renames it. Nothing the team's file owns changes | The same |

To rename a repo, change its GitHub name and list the old one:

```yaml
- kind: repository
  handle: etl
  spec:
    github: {name: acme-pipeline}
    previously: [acme-etl]
```

After `name_changed`, the fix depends on which name you want. List the repo's GitHub name in
`previously` to have treepos rename it, or write that name in the entry to keep it. If the entry is for
a different repo, give it a new handle. When it's a team's repo, the repos in the team's file go on as
usual meanwhile.

A name is never taken from a repo that still has it, so two repos can't swap names in one run. Rename
one to a name nothing has, then the other, and then the first again, with a run after each. An
archived repo has its name too: to use the name of one you're dropping, rename that one first, run, and
then remove its entry.

`repo_replaced` is given whenever a run makes a repo while one from the same file, or with the same
handle, isn't in any file it could read: they may be one repo under a new name. If they are, list the
old name in `previously` before the plan is applied. If they aren't, there's nothing to do.

### Which file owns a repo

| What changes | What a run does | While another file is broken |
|---|---|---|
| You move a repo's entry to another file | Updates its marks to the new owner | Error, `owner_change_waiting`. The repo is left as it is until the broken file is fixed |
| You move a team's entry to another file | Updates the marks of the team's repo. Nothing the team's file owns changes | Error, `owner_change_waiting`. The team's repo, and everything its file declares, is left as it is until the broken file is fixed |

The handle can change in the same move, and so can the GitHub name, with the old one in `previously`.

### Adding and removing entries

| What changes | What a run does | While another file is broken |
|---|---|---|
| You add an entry, and no repo has its name | Makes the repo | The same |
| You add an entry for a repo treepos doesn't manage | Takes it over and sets every setting, with the warning `repo_claimed` | The same |
| You add an entry for a repo treepos archived | Restores it and sets every setting, with the warning `repo_claimed` | The same |
| You remove a repo's entry | Archives it. A repo is never deleted | Nothing. It's archived later |
| You remove a team's entry | Archives the team's repo and every repo below it that no other file lists | Nothing. They're archived later |

### Two entries for one repo

An error here stops the whole file it's on: nothing is planned for that file, or for anything below
it, until it's fixed. Every other file goes on, but nothing is archived and no repo changes owner
meanwhile, as with any broken file.

| What changes | What a run does | While another file is broken |
|---|---|---|
| Two entries in one file have one GitHub name | Error on that file, `name_claimed_twice` | The same |
| Two entries in one file have one handle | Error on that file, `duplicate_entry` | The same |
| You add an entry for a repo another file owns and lists | Error on the file you added it to, `name_claimed_twice`. The owner keeps the repo | The same |
| Two files add an entry for one new repo, and one file is above the other | The higher file's entry makes the repo. Error on the lower file, `name_claimed_twice` | The same |
| Two files add an entry for one new repo, and neither is above the other | Error on both files, `name_claimed_twice`. The repo isn't made | The same |
| You add an entry for a repo a broken file owns | As the rows above, once it's fixed | Error, `owner_change_waiting`. Once the file is fixed, the repo is yours only if that file doesn't list it. If it does, the error becomes `name_claimed_twice` |

A name in `previously` counts too, while a repo on GitHub still has it and would be renamed. Case
doesn't matter: `Web` and `web` are one GitHub name.

## When a team's repo is deleted by hand

The repos its file owned have no owner until the team's repo is made again, which the next run does if
its entry is still there and its file can still be read. The same run gives them back to it, unless
another file is broken, when that waits. Until they're given back, another file that lists one of them
is an error on both files.
