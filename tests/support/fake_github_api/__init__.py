"""GitHub's REST API as the GitHub adapter's client protocols see it, kept in memory.

One fake fills each kind's client protocol of `treepos.adapters.github_api.api` (teams, org
members, team members, repos, mark properties and the org), each over one `SharedFake`, and
`FakeGitHubApi`, a facade over all six, fills every protocol at once, for a test that spans kinds.
The adapter's real readers and writers run against them with no HTTP. They keep their state in the
in-memory GitHub (`SharedFake.github`), and what GitHub's rules say is that GitHub's: every write
but defining custom properties goes through its writers (an archive through `ArchiveRepo`, so a
marked repo's archive is refused where the org doesn't define the marks, a state GitHub can't be
in), and where its readers say who is in the org, who is in a team and which teams there are, the
fakes read them there, so a rule changed in the in-memory GitHub is felt by every contract run over
them.

What the fakes own is how GitHub's REST API shows what the in-memory GitHub holds, which the
in-memory GitHub, a model of GitHub's state and rules, has no place for. Each module's docstring
names what its fake owns.

What the in-memory GitHub can't hold, because GitHub holds it in ways treepos doesn't (a slug
GitHub gave a team that isn't its name's, a repo visibility treepos doesn't know, a listing that
can't be read), a test says to the fake itself: the shared fake's `reslug`, `lists_team_as`,
`lists_team_also`, `lists_invitation_also` and `account_is_gone`, and a kind's own, such as the
repos fake's `lists_repo_as`. A call that must fail is the shared fake's `fail`. Every call to
any kind's fake is logged in the shared fake's `calls`, and the writes among them in `writes`, for
a test about what's never sent, the order, or what a read costs.
"""
