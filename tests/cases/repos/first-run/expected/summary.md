### treepos plan

Errors: 0, warnings: 1, info: 0. Operations to apply to acme: 3.

| # | Operation | Target | Changes |
| --- | --- | --- | --- |
| 1 | define | mark\_properties | definitions |
| 2 | mark | repository repo\_id\=812044 name\=\"acme\-runner\" | marks |
| 3 | create | repository name\=\"api\" | visibility\, topics\, marks |

- warning repo\_claimed acme\: repo acme\-runner\, which isn\'t marked managed\, is claimed\: the plan sets every setting
