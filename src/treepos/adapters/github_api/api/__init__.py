"""The small client protocols the GitHub adapter is written against: only the calls it makes, one
module for each kind, and the data and errors they share.

githubkit fills them, and is pre-1.0, so the protocols contain it: another client, such as plain
httpx, fills the same protocols without the readers and writers changing. Each call gives GitHub's
data as plain values, and a failure as an `ApiError`. A protocol two kinds read from, such as the
org's teams or members, is declared once and composed into each kind's.
"""
