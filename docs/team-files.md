# Keeping a team's file in its own repo

A repo's `config` can be a ref to a file in that repo, so the team that writes to the repo writes its
settings too. The file can't be there before the repo is, and treepos never adds files to a repo, so a
new one takes three steps:

1. **Add the repo without its `config`**, and let a run apply it. It makes the repo.

   ```yaml
   repositories:
     - kind: repository
       handle: data
       spec:
         github: {name: data}
   ```

2. **Add the file to the new repo**, such as `.treepos/base.yaml` on `main`. Its handle is the one its ref
   has in step 3:

   ```yaml
   kind: repository_config
   handle: data
   spec:
     github: {visibility: private}
   ```

   Whoever adds it needs to be able to write to the repo, which at first only the org's owners can,
   unless the org's `base_permission` lets every member.

3. **Add the ref.** The next run reads the file.

   ```yaml
   repositories:
     - kind: repository
       handle: data
       spec:
         github: {name: data}
         config:
           kind: ref/repo
           handle: data
           spec:
             repo: acme/data  # owner/name, as GitHub names it: treepos adds no owner
             path: .treepos/base.yaml
             at: {kind: revision/branch, handle: main, spec: {name: main}}
   ```

A ref written before its repo is made is an error, `ref_repo_missing`, which lists these steps.
Nothing is made or changed for that repo, and nothing in the org is archived or removed, until the
ref is taken out or the repo and its file are there.
