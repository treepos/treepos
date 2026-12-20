# Testing

How treepos is tested, and how to write a test that fits. Tests come first, as
[the principles](principles.md#beyond-solid) say: watch the test fail for the right reason before
you make it pass. **A test changes only when the behaviour it tests does**: a refactor, a new
feature or a fix elsewhere leaves it as it is, so it says only what it's about, and asserts only
that.

```sh
uv run pytest                                   # everything
uv run pytest tests/framework -q                # one part
uv run pytest -k "branch_name" -q               # tests whose name matches
HYPOTHESIS_PROFILE=explore uv run pytest -q     # property tests, searching harder
uv run pytest -q --cov                          # with line and branch coverage, as a push runs
```

The pytest hook reports coverage, each file's missed lines and branches, with no minimum: it says
where a test is missing, never that one is enough. A missed line that matters gets a test of its
own, not a test written to reach it.

## Where a test goes

**Tests mirror the code.** The tests for `src/treepos/framework/holds.py` are in
`tests/framework/test_holds.py`, and a kind's in its own folder: `src/treepos/kinds/ref/file/locate.py`
is tested by `tests/kinds/ref/file/test_locate.py`. A module with no behaviour of its own needs no
test file: a type alias, a protocol, a bare exception, a plain dataclass, or a spec with only
fields, which its kind's tests read.

**A helper that's only how another module does its work is tested through that module.** Tests
of its own would change whenever that module is refactored, though what it does hadn't:
`github/team/seen.py`, what a change to a team expects, is tested by the tests of `diff.py` and
`order.py`, which use it, so it can be folded into them, or split again, with no test changed. A
module with a rule of its own, one that would change only when that rule does, keeps its own
file: a GitHub rule (`slug.py`), a format (`marks.py`), or what modules in other packages use.

**A behaviour is tested where it's decided.** A handle's format is tested in `test_handle.py`, not
again through every step that reads a handle. A test of a larger step, such as validating an
object, keeps only the cases that show what that step does with what's below it, such as turning
a validation error into a finding at its field.

| Kind of test | Where | Tests |
|---|---|---|
| **Unit** | `tests/<path of the module>/test_<module>.py`; for what a package's `__init__.py` holds, such as a kind's declaration, `test_<package>.py` in the package's own folder | One module's behaviour, through its public functions and types |
| **Contract** | `tests/contracts/<port or object type>.py`, run from each adapter's test | What every implementation of a port keeps ([below](#ports-fakes-and-contract-tests)) |
| **Sandbox** | `tests/<path of the module>/test_<module>_sandbox.py`, beside the module's unit tests | One GitHub adapter module against the sandbox org: its contract suite, and what only GitHub shows ([below](#ports-fakes-and-contract-tests)) |
| **Walk** | `tests/phases/<phase>/`, named for what it walks | One phase's modules over several objects, with a small catalogue the test builds |
| **Property** | Beside the unit tests of what they test | An invariant over every input Hypothesis builds ([below](#property-tests)) |
| **Scenario** | `tests/scenarios/test_<behaviour>.py` | Kinds or object types working together, planned and applied over the in-memory GitHub, where the cases are too many for case folders: what a doc promises, or types reconciled together until nothing is left to plan |
| **Case** | `tests/cases/<area>/<case>/`, run by `tests/test_cases.py` | A command run end to end from a folder of files, against golden files ([below](#test-cases)) |
| **Support** | `tests/support/test_<helper>.py` | A helper in `tests/support/`, as a unit test does a module |

**To check where a test goes**, ask of each test in a file:

1. **What does it check, and where is that decided?** Name the one module that decides it: the
   mechanism, not the kind that gives it its input; the code that makes a change, not what reads
   it back; and, for a helper that's only how another module does its work, that module. A
   scenario has none, as what it checks is the modules together.
2. **Is it in that module's file, by the table?** If not, move it there, making the file if there
   is none. A file that tests several modules is split, and one named for a topic, or for when it
   was written, is renamed for its module.
3. **Is the same behaviour tested in another file too?** Keep the test where the behaviour is
   decided; a larger step keeps only the case that shows what it does with it. An adapter's own
   tests leave out what its contract suite tests.
4. **Does a module with behaviour have no test file?** That's a gap, even if other tests reach it:
   test it in its own file, unless it's a helper that's only how another module does its work.

`tests/test_layout.py` checks each test file's name: it's a module's, a package's or a helper's,
with `_sandbox` after it for a sandbox test, or a scenario, or one of the few files the check lists
with its reason. The rest is for a reader to check.

**Functions more than one test file needs live in `tests/support/`**, imported as
`tests.support`. Example kinds and data stay in the test file that uses them, so it shows what it
relies on.

## Test data

**A test writes only the values it's about; a builder in `tests/support/` gives the rest.** So a
field a kind gains, or a setting treepos comes to keep, changes the builder, not every test that
happens to hold one. Each builder has tests of its own, and its docstring says what it gives.

| Module | Gives |
|---|---|
| `org.py`, `people.py`, `trees.py` | Written objects that build: `organization(...)`, `people(...)` and `account(...)`, `team(...)` and `policy(...)` |
| `walk.py` | `written(...)`, `built(...)`, `built_ok(...)`, which fails the test unless it builds, `built_codes(...)`, each finding as where and its code, `read_files(...)` and `compiled(...)` |
| `stub_kinds.py` | A stub of each shipped kind, and `kinds(...)`, a catalogue of the kinds a test gives and a stub of each other one ([below](#test-kinds-with-a-catalogue-of-their-own)) |
| `runner_repo.py` | A runner repo on disk, its org and live state, and the arguments to plan and apply it |
| `org_files.py` | An org as its files, each a list of `repo(...)` and `team(...)`, planned and applied for real, and what a plan does as short lines |
| `github_state.py` | `live_state(acme={...})` and `settled_github("acme")`, each org settled |
| `repo.py`, `team_models.py`, `github_data.py` | GitHub's models by keyword: `repo(...)`, `team_model(...)`, `repo_data(...)`, `team_data(...)`, and `string_properties(...)`, an org's string properties by name; a run, a repo's marks and the same as its custom property values |
| `repo_operations.py` | Each repo operation and how the plan format writes it, which describe's and read_back's tests share |
| `github_answers.py`, `api_errors.py` | GitHub's answers, for respx, and the client's errors |
| `githubkit_client.py` | A transport whose retries are quick, and what a request sent, for the githubkit clients' tests |
| `retrying.py` | The run's retry policy with waits of a millisecond, for a test of what's tried again |
| `fake_github_api/` | A fake of each kind's GitHub client, through the in-memory GitHub, and `FakeGitHubApi`, all of them at once for a test that spans kinds |
| `memory_live.py`, `sandbox.py`, `sandbox_people.py`, `private_key.py` | Live state opened as signed-in GitHub over the in-memory one; the sandbox org's setup, waiting for GitHub to settle, and telling a write GitHub refused from one it took; the sandbox's two people, its owner and a spare account that joins and leaves; a key to sign with |
| `rate_limits.py` | The sandbox clients' retry policy, which stops the run at a rate limit, and `STOP`, which `tests/conftest.py` skips the rest of the run by |
| `toy_type.py` | A toy object type, with inert hooks but those a test gives, and a run to give them |
| `cases.py` | What a test case compares: `masked`, and `scoped` to what it's about |
| `plans.py` | A plan's operations by what each is, never by where it is (`planned`, `operation`), an apply's `statuses`, and `edited_plan` to change a plan file |

- **A settled org is as treepos keeps one unless written**, read from the `organization` kind
  itself, so a test that isn't about an org's settings plans none. A test about them starts from
  the in-memory GitHub's own new org, as GitHub makes one.
- **The values a test is about stay in the test**, passed to the builder
  (`organization(teams=[...])`), never hidden in shared setup; a reader sees from the test alone
  why it holds.
- **The object a test is about isn't built for it**: the `organization` kind's own tests write the
  org out, as the thing they test.

## Ports, fakes and contract tests

**Code that reaches outside does it through a port**, a `Protocol` in `src/treepos/ports/`: reading a
file, rendering it, reading secrets, and a reader and a writer for each GitHub object type
([architecture](../architecture.md#how-a-github-object-is-written)). A GitHub object type's
contract suite is GitHub's rules for it; a test marked `unverified` states one research doesn't
record from GitHub's docs, for each sandbox org run to confirm (`pytest -m unverified`), so it
keeps the mark once confirmed. The rest is pure
([architecture](../architecture.md#the-phases)), so a test passes it plain values and checks what
comes back.

**A test replaces a port with a fake: a real, simple implementation**, such as the in-memory source
in `src/treepos/adapters/memory_source/`. Fakes live with the adapters, not in the tests, since
previews use them too; a fake only tests need, such as the GitHub client's below, lives in
`tests/support/`.

**A run reaches the world only through the `Services` it's given**, which
`src/treepos/pipeline/services.py` lists. The command line gives the real ones; a pipeline test
gives its own, such as `tests/support/memory_live.py`'s, so a run against GitHub is tested with no
HTTP.

**Every implementation of a port, fake or real, runs the port's contract suite.** The suite is a
class of tests in `tests/contracts/`, never collected itself; an adapter's test file subclasses it
and says how to make one:

```python
class TestMemorySource(SourceContract):
    def make(self, files: Mapping[FileAt, str]) -> Source: ...
```

So a fake can't drift from the real adapter: if one behaved differently, the same test would fail
for it. An adapter's own test file adds only what's particular to it.

**The GitHub adapter runs its contract suites over a fake of the GitHub client**, in every run:
`tests/support/fake_github_api/`, one for each kind's client, which writes and reads through the
in-memory GitHub, so GitHub's rules are kept in one place and the adapter's readers and writers are
held to the same contracts as the fake they stand beside. The fakes own only what GitHub's API
shows that the in-memory GitHub has no place for, such as slugs and how a listing reports a team's
members, and each module's docstring names what its fake owns. A test checks the calls it sends
only where what isn't sent, the order, or what a read costs is the behaviour. **It runs them
against a sandbox org too**, marked `sandbox`, and only where `TREEPOS_SANDBOX_ORG` names an org
whose objects it may delete and make, with a token for it in `TREEPOS_SANDBOX_TOKEN`, and, for
the member tests, a spare account's own in `TREEPOS_SANDBOX_MEMBER_TOKEN`, and never against an
org anyone uses: in CI, nightly and by hand, in
[github-api-sandbox-tests.yml](../../.github/workflows/github-api-sandbox-tests.yml), against the
org its environment names ([github-setup.md](github-setup.md#7-make-the-sandbox-environment)), never
for a pull request.
A contract test never assumes a write shows at once: it reads and asserts after one through
`settled` (`tests/contracts/settling.py`, which says why), and the sandbox's setup waits for the
repos and teams it makes to show before a test writes to them.

**A contract test of an adapter names properties and values, never marks**, which are the object
type's reading of them: the repos contract holds two string properties' values, and the type's own
tests read them as marks (`as_read`). Likewise the mark properties contract names arbitrary
property definitions, never treepos's: which an org should define, and whether it has, are the
type's too.

**Each setting has a contract test of its own**, so a failure names the setting GitHub treats
differently: a type's contract lists a change to each in `EACH`, those GitHub ties together as one
change, and the few it can't test there in `NOT_IN_EACH`, with the reason.
`tests/contracts/test_each_setting.py` fails for a setting in neither.

The client itself is tested by replaying GitHub's answers with respx, built in
`tests/support/github_answers.py` from GitHub's published schema until a sandbox run records real
ones. A test that replays answers for a whole run, such as a command's, gives the ones it's about
and answers every other read with one catch-all route, so a type that reads a new endpoint changes
none of it.

**A change to the boundary with GitHub runs against the sandbox before it's merged**, as only
GitHub shows whether it still holds. The boundary is what talks to GitHub and what stands in for
it:

- the GitHub adapter (`src/treepos/adapters/github_api/`), its ports
  (`src/treepos/ports/github.py`, `src/treepos/ports/sign_in.py`), and what picks the credential
  and opens the adapter with it (`src/treepos/pipeline/sign_in/`);
- the in-memory GitHub (`src/treepos/adapters/memory_github/`,
  `src/treepos/pipeline/memory_github.py`);
- the test doubles of GitHub (`tests/support/fake_github_api/`, `github_answers.py`,
  `githubkit_client.py`, `api_errors.py`, `github_state.py`, `memory_live.py`, `retrying.py`),
  the contracts (`tests/contracts/`), and the sandbox tests and their support
  (`tests/support/sandbox.py`, `rate_limits.py`);
- githubkit, in `pyproject.toml` and `uv.lock`.

A pull request that touches any of it has a passing sandbox run of its last commit before it's
merged, and says so under *How it's tested*. The maintainer, who holds the CI org's token, makes
the run with `pytest -m sandbox` against that org from a terminal, though not while the nightly run
is running, as two runs undo each other's work. A failure GitHub's timing explains is run again,
never merged past. A rate limit stops the run, as
[`rate_limits.py`](../../tests/support/rate_limits.py) says, since carrying on while limited may get
the token banned: a stopped run isn't a passing one, so run it again once the limit resets. The
org's invitations a day running out stops only the tests marked `invites`, and the rest of the run
goes on; a run they didn't pass in isn't a passing one either, so run them again once the
invitations free up. The run signs in with its token as a fine-grained PAT
(`tests/adapters/github_api/sign_in/test_fine_grained_pat_sandbox.py`); signing in as an App isn't
tested against GitHub yet, since no App is installed on the CI org.

**A mock is for checking a call that no fake can show**, such as a write to GitHub that must not
happen. Make it from the port, `create_autospec(Source, instance=True)`, so it fails as soon as the
port changes. Never patch treepos's own modules (`mock.patch`, `monkeypatch` on treepos code): a
test that has to is a sign that code needs a port. The process boundary, the environment and the
clock, may be patched.

## Test kinds with a catalogue of their own

**The framework and the phases are tested with small example kinds the test declares**, and a
catalogue built from just those (`Catalogue.build([...])`), so a test shows every rule it relies on
and a change to a shipped kind never breaks it. A phase test that needs a pass-through or a ref uses
a toy one; a policy's rules are tested in the policy kind's tests.

**A shipped kind's tests build their trees with `kinds(...)`** (`tests/support/stub_kinds.py`): the
kind they're about and those its code reads, real, and a stub of each other kind. A stub stands in
its kind's place in the tree and holds only what its kind holds, but takes nothing else and does
nothing, so a change to another kind never breaks a kind's tests, and changes its stub only where it
changes that kind's place in the tree or a field holding others. A test writes only what its own
kinds read: a team's tree check writes `written("organization", "acme", teams=[...])`, with none of
the org's own settings. Where a test needs another kind's fields, as a policy's rules do, it
declares an example kind with them (`tests/kinds/policy/evaluate/test_target.py`).

## Property tests

For a parser, a round trip or an invariant, write a property with
[Hypothesis](https://hypothesis.readthedocs.io/): say what holds for every input, and let it search
for one that breaks it. Check against an independent answer where there is one: the path test
computes where a relative path should land and requires exactly that, or a refusal exactly when it
leaves the repo or names a folder. Compare values as JSON where Python's `==` would blur types
(`True == 1`), with `as_json` (`tests/support/as_json.py`).

**A round-trip property draws everything its format holds**, as the live-state file's and a
team plan's do (`tests/adapters/memory_github/test_live_state.py`,
`tests/github/team/test_read_back.py`): a field the format comes to hold is a line in the
property's strategy, not a round trip written out beside it. The examples beside it show what a
round trip can't: a spelling written by hand and read, a value refused, or what's left out of
what's written. A value the strategy would rarely draw, such as a name YAML would read otherwise,
is an `@example` on the property.

For what must hold over any sequence of changes, write a state machine
(`hypothesis.stateful.RuleBasedStateMachine`): each rule a change, and each invariant what holds
after every one. `tests/scenarios/test_converging.py` changes a tree, or GitHub by hand, and plans
and applies after each change. As each step runs a whole plan and apply, it runs fewer examples than
the profile's.

**The default profile, in `tests/conftest.py`, runs the same examples every time**, with no
deadline, so a slow runner never fails a test that passes elsewhere. `HYPOTHESIS_PROFILE=explore`
searches afresh with many more examples; run it after changing what a property tests. Keep inputs
bounded, in size and depth, so a run stays quick.

## Mutation tests

Coverage says which lines a test reaches, not which cases it leaves out. To find those,
[`scripts/mutate.py`](../../scripts/mutate.py) makes small changes to one module, such as `<` to
`<=` or `continue` to `break`, runs the module's own tests against each, and lists the changes no
test failed on. A change in a type annotation isn't listed, as it alters nothing, unless it's to a
call or a value there, such as `Field(ge=1)` in `Annotated[int, Field(ge=1)]`, which pydantic runs.
From the repo's root:

```sh
uv run --group mutation python scripts/mutate.py src/treepos/core/paths.py   # against tests/core
uv run --group mutation python scripts/mutate.py src/treepos/core/paths.py tests/core/test_paths.py
```

Run it after changing what a module decides; it runs the tests once for each change, so it's never
a gate. A change listed is a case to test, unless it can't change behaviour, such as `<` to `!=`
where the two never differ: a reader tells them apart. It runs against the module's own tests, the
folder mirroring its package unless others are named, so a case tested only from another module's
shows up too, as a behaviour not tested where it's decided.

It runs the tests on the module as it is first, and stops if they fail, since then no change could
survive them. A change whose tests run ten times as long as that, and at least ten seconds, is
taken to loop forever and counted as failed on. It changes the module in place while it runs, so
the module must be committed as it is, and it's checked out again after. It fails if a change's
tests couldn't run, naming each such change, rather than leave it out.

## Test cases

**A case is a folder, and its command line is one anyone can run there by hand.** It holds
`case.yaml`, with the arguments after `treepos` (`run:`) and the exit code they give (`exit:`), and
the files the command reads: the runner repo under `repos/<owner>/<name>/`, its top file among
them, and a live state in `github.yaml`. Each case runs in a copy of its folder, with nothing
shared between cases, and with no environment, so no setting of the run a shell holds is read. A
case that runs after another, such as an apply after the plan it applies, names it in `after:`,
and starts from that case's files and what its run writes, run again, never its golden files. A
sources file and a bounds document come with the options that read them.

- **A case says what it's about, and is compared on that alone.** `about:` is `all`, or the kinds
  of operation (or `all` of them) and the codes of finding the case shows:
  `about: {operations: [repository], findings: [repo_claimed]}`. The plan it writes then keeps what
  the run decided, never its header: only those operations, numbered among themselves and needing
  only each other, and only those findings, counted again; its stderr keeps those findings' lines
  and every line that isn't a warning's or an info's. A warning, an info or an operation of another kind, such as a warning another feature
  adds, rewrites none of its golden files.
- **Every error is kept, whatever a case is about**, with what the run decides as a whole: whether
  it's ok, and which nodes are held, by every code that holds them. These change what's planned, so
  the case fails on them anyway, and its golden files then say why.
- **A kind or code listed shows its absence too**: a case about a refused repo lists `repository`
  to show nothing of it is planned, and one about a held node lists `operations: all`. A case
  lists at least one, and every name is checked against the object types and the codes, so a
  misspelling fails rather than hiding everything.
- **A few cases are about `all`**, on purpose: a first run, each apply, a run that can't start, and
  an org already as its tree says, with something of every object type, which plans and finds
  nothing.
  They catch what no scoped case shows, such as an operation a change plans where it shouldn't, and
  are the ones a change to everything's output rewrites.
- **Golden files are compared byte for byte**, after the masking below and narrowing to what the
  case is about. Every file the command writes or changes, and its stderr as `stderr.txt`, is in
  the case's `expected/`. The formats fix their key and list order, so a difference is a real one.
- **Only what changes for a reason the case isn't about is masked**, where a file is kept whole,
  such as a case about `all` or an apply's result: a plan's ID and time are fixed; the engine's
  version is written `[VERSION]`, so a release rewrites no golden file; and the snapshot of the live
  state the case read is written `[SNAPSHOT]`, so an edit to a case's input doesn't change its
  golden files through the snapshot alone. The fields stay, and a version that isn't treepos's own,
  or a snapshot of any other live state, is kept, so it fails.
- **Golden files are rewritten only by `pytest --update-golden`**, and the rewrite is reviewed in
  the diff like code: a golden file is a claim about what the command does.
- **Every plan case is held to the invariant** that its plan, applied to the live state it was made
  from, leaves nothing to plan, or, where it read no tree and so names no org, is refused; and every
  case to its exit code and to deleting none of its files, whatever it's about.
- **A case shows one behaviour**, with nothing else in its files changing the result, and says
  which in a comment at the top of its `case.yaml`. Its live state defines treepos's mark
  properties unless defining them is the behaviour.

## How a test reads

- **Its name says the behaviour**, as a sentence:
  `test_a_field_holds_only_its_kinds`, never `test_validate_3`. A file's
  docstring says what part it tests.
- **One behaviour per test**: arrange, act, then assert. A table of cases is one
  `pytest.mark.parametrize`, with `ids` where the values don't read on their own.
- **Assert what a reader would check**: a finding's code, its node, its field and its params, the
  value returned, the error raised. A message is asserted where its wording is the behaviour, once
  per message, matching what sets it apart (`pytest.raises(..., match=...)`). A contract doesn't
  pin an implementation's wording.
- **A test can't pass by finding nothing.** It asserts the exact codes or values it's about, never
  a subset (`<=`) or that something was found (`!= []`), and a closed value it names comes from its
  type, such as `Code.NODE_HELD`, or through the builder that checks it, so a rename fails it.
- **A behaviour decided below is tested there**, such as a path's or a login's form, or who counts
  as a member: a kind that reads it keeps one test showing it does, never the rule's cases again.
- **Assert only the behaviour the test is about.** A test of how a team is planned checks the
  team's operations, not every operation the plan holds; a whole plan is asserted only where
  nothing else being planned is the behaviour, such as a phase test over the types it builds, or a
  plan applied leaving nothing to plan. Findings likewise: a test of a step asserts every finding
  that step makes, but one that runs several, such as a whole plan or a command, asserts the codes
  it's about, never the whole list, its order, or that there are none, so a warning another step
  adds breaks none of it; a run with nothing wrong shows it by being ok, or by its exit code.
- **Nothing shared changes.** A test never changes a module-level value; it builds anything it
  changes. No test depends on another's order. The one exception is a sandbox run's stop at a
  rate limit, which is meant to reach every later test, or at the org's invitations a day running
  out, every later test that invites (`tests/support/rate_limits.py`).
- **No network, no clock, no real files.** A test that needs files uses a fake source, and one that
  must touch the disk uses `tmp_path`.
