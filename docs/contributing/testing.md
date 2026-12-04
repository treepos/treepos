# Testing

How treepos is tested, and how to write a test that fits. Tests come first, as
[the principles](principles.md#beyond-solid) say: watch the test fail for the right reason before
you make it pass.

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

**A behaviour is tested where it's decided.** A handle's format is tested in `test_handle.py`, not
again through every step that reads a handle. A test of a larger step, such as validating an
object, keeps only the cases that show what that step does with what's below it, such as turning
a validation error into a finding at its field.

| Kind of test | Where | Tests |
|---|---|---|
| **Unit** | `tests/<path of the module>/test_<module>.py` | One module's behaviour, through its public functions and types |
| **Contract** | `tests/contracts/<port>.py`, run from each adapter's test | What every implementation of a port keeps ([below](#ports-fakes-and-contract-tests)) |
| **Walk** | `tests/phases/<phase>/` | A phase over several objects, with a small catalogue the test builds |
| **Property** | Beside the unit tests of what they test | An invariant over every input Hypothesis builds ([below](#property-tests)) |
| **Case** | `tests/cases/<area>/<case>/`, run by `tests/test_cases.py` | A command run end to end from a folder of files, against golden files ([below](#test-cases)) |
| **Compatibility** | `tests/test_snapshots.py`, against `tests/snapshots/` | That a released kind line never changes what it accepts ([below](#snapshots)) |

**Functions more than one test file needs live in `tests/support/`**, imported as
`tests.support`. Example kinds and data stay in the test file that uses them, so it shows what it
relies on.

## Ports, fakes and contract tests

**Code that reaches outside does it through a port**, a `Protocol` in `src/treepos/ports/`: reading a
file, rendering it, and a reader and a writer for each GitHub object type
([architecture](../architecture.md#how-a-github-object-is-written)). A GitHub object type's
contract suite is GitHub's rules for it; a test marked `unverified` states one research doesn't
record from GitHub's docs, for a sandbox org run to confirm (`pytest -m unverified`). The rest is pure ([architecture](../architecture.md#the-phases)),
so a test passes it plain values and checks what comes back.

**A test replaces a port with a fake: a real, simple implementation**, such as the in-memory source
in `src/treepos/adapters/memory_source/`. Fakes live with the adapters, not in the tests, since
previews use them too.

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

**The GitHub adapter runs its contract suites against a sandbox org**, marked `sandbox`, and only
where `TREEPOS_SANDBOX_ORG` names an org whose objects it may delete and make, with a token for it
in `TREEPOS_SANDBOX_TOKEN`; never in CI, and never against an org anyone uses. Everywhere else, its
own tests replay GitHub's answers with respx, written from GitHub's published schema until a
sandbox run records real ones.

**A mock is for checking a call that no fake can show**, such as a write to GitHub that must not
happen. Make it from the port, `create_autospec(Source, instance=True)`, so it fails as soon as the
port changes. Never patch treepos's own modules (`mock.patch`, `monkeypatch` on treepos code): a
test that has to is a sign that code needs a port. The process boundary, the environment and the
clock, may be patched.

## Test kinds with a catalogue of their own

**The framework and the phases are tested with small example kinds the test declares**, and a
catalogue built from just those (`Catalogue.build([...])`), so a test shows every rule it relies on
and a change to a shipped kind never breaks it. Only a shipped kind's own tests read the shipped
`CATALOGUE`.

## Property tests

For a parser, a round trip or an invariant, write a property with
[Hypothesis](https://hypothesis.readthedocs.io/): say what holds for every input, and let it search
for one that breaks it. Check against an independent answer where there is one: the path test
computes where a relative path should land and requires exactly that, or a refusal exactly when it
leaves the repo or names a folder. Compare values as JSON where Python's `==` would blur types
(`True == 1`).

**The default profile, in `tests/conftest.py`, runs the same examples every time**, with no
deadline, so a slow runner never fails a test that passes elsewhere. `HYPOTHESIS_PROFILE=explore`
searches afresh with many more examples; run it after changing what a property tests. Keep inputs
bounded, in size and depth, so a run stays quick.

## Test cases

**A case is a folder, and its command line is one anyone can run there by hand.** It holds
`case.yaml`, with the arguments after `treepos` (`run:`) and the exit code they give (`exit:`), and
the files the command reads: the runner repo under `repos/<owner>/<name>/`, a live state in
`github.yaml`. A case that runs after another, such as an apply after the plan it applies, names it
in `after:`, and starts from that case's files and what it wrote. Each case runs in a copy of its
folder. A sources file and a bounds document come with the options that read them.

- **Golden files are compared byte for byte**, after the masking below. Every file the command
  writes or changes, and its stderr as `stderr.txt`, is in the case's `expected/`. The formats fix
  their key and list order, so a difference is a real one.
- **Only what changes for a reason the case isn't about is masked**: a plan's ID and time are
  fixed, and the engine's version is written `[VERSION]`, so a release changes no golden file.
  The engine's field stays, and a version that isn't treepos's own is kept, so it fails.
- **Golden files are rewritten only by `pytest --update-golden`**, and the rewrite is reviewed in
  the diff like code: a golden file is a claim about what the command does.
- **Every plan case is held to the invariant** that its plan, applied to the live state it was made
  from, leaves nothing to plan.
- **A case shows one behaviour**, with nothing else in its files changing the result, and says
  which in a comment at the top of its `case.yaml`.

## Snapshots

**The engine reads a released kind line's files the same at every release, so what the line's
model accepts never changes.** `tests/snapshots/<kind>/<line>.json` is each line's snapshot: the
JSON Schema pydantic writes for its envelope, each shared type written in place, so a change to
one shows in every line that uses it, and the lines its version accepts in each field that holds
objects. A type checked by a pattern gives it with `WithJsonSchema`, so its snapshot holds the
pattern. `tests/test_snapshots.py` holds the snapshots to these rules:

- **Each snapshot is what its line gives.** `pytest --update-golden` rewrites them, for the diff to
  be reviewed, but never as the rule below refuses, and never writes afresh a released one that's
  gone. The test reads only this checkout, so a released snapshot edited by hand to match, or a
  line taken out of `released.txt`, shows only in the diff: reviewing those is the reviewer's.
- **A released line's snapshot changes only in its descriptions, titles and examples**, as a PATCH
  may, and in the order of lists whose order means nothing, such as `required`.
  `tests/snapshots/released.txt` lists the released lines, and a release adds its own
  ([releasing.md](releasing.md#make-a-release)). A change to what one accepts is a new line.

**A snapshot holds only what a schema can show**: fields, types, defaults, patterns and limits,
and what each holding field accepts. A check written in code, such as a model validator or a repo
name's `.git` rule, isn't in it, so a released line's checks in code change only with a new line
too, held by their own tests and the test cases. When a pydantic upgrade changes how it writes a
schema but not what a line accepts, that upgrade's pull request rewrites the released snapshots by
hand, and says so.

## How a test reads

- **Its name says the behaviour**, as a sentence:
  `test_a_held_object_must_be_at_a_version_its_holder_accepts`, never `test_validate_3`. A file's
  docstring says what part it tests.
- **One behaviour per test**: arrange, act, then assert. A table of cases is one
  `pytest.mark.parametrize`, with `ids` where the values don't read on their own.
- **Assert what a reader would check**: a finding's code, its field and its summary, the value
  returned, the error raised, and its message where the message is the behaviour
  (`pytest.raises(..., match=...)`). A contract doesn't pin an implementation's wording.
- **Nothing shared changes.** A test never changes a module-level value; it builds anything it
  changes. No test depends on another's order.
- **No network, no clock, no real files.** A test that needs files uses a fake source, and one that
  must touch the disk uses `tmp_path`.
