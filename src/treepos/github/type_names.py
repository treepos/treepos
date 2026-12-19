"""The name of each object type, which plans know it by.

They live here, in a module that imports nothing, so one type can name another, such as a team's
members their team, without importing it.
"""

MARK_PROPERTIES = "mark_properties"
ORG_MEMBER = "org_member"
ORGANIZATION = "organization"
REPOSITORY = "repository"
RULESET = "ruleset"
TEAM = "team"
TEAM_ACCESS = "team_access"
TEAM_MEMBER = "team_member"
