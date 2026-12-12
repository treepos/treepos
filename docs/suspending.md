# Removing someone at once

To get someone out of the org now, whatever the rest of your files say, add their account's ID to
`suspended` in the org's file:

```yaml
kind: organization
handle: acme
spec:
  # ...
  suspended: [1234567]  # `gh api users/<login> --jq .id` prints it
```

The next run that applies removes them from the org, before anything else it does. An invitation they
haven't accepted is cancelled. While they're in `suspended` they're never invited back, even if a list
of members still names them: that's a warning, `member_suspended`.

**It doesn't wait for a broken file.** Anyone else is removed once the org's `owners` and
`members` no longer list them, and that waits only for the org's own file: while it or its people file has a mistake or
can't be read, nobody else is removed, since it's what lists them. A broken team's file holds
nobody in the org, since a team can only list the org's members.

Someone in `suspended` stays in the org when:

- **The run can't plan**, as it can't read the org's own file or the runner file, such as when its YAML
  is wrong or it has a field treepos doesn't know, or it can't sign in to GitHub or read who the org's
  members are.
- **They're a break-glass owner**, which is an error, `break_glass_suspended`, until `break_glass` or
  `suspended` changes. While treepos can't find a `break_glass` handle's account, such as when the
  people file can't be read, nobody in `suspended` is removed, as any of them could be that owner.
- **They're the account treepos runs as.**
