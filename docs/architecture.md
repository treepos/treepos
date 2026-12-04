# Architecture

How the CLI's code is cut. **Phases own the flow, kinds and GitHub object types own what's
particular to them, and the catalogue holds them.** A phase is a function from one value to the
next, and reads a kind only through the framework, so a new kind never changes a phase and a new
phase never edits every kind.

## The phases

```
compile    files -> each object validated, policies checked, refs rendered -> the built tree
desired    the built tree -> the GitHub objects it describes, each with its node and former addresses
observe    GitHub -> each object type's live objects, by address; a type it couldn't read is unknown
reconcile  desired + observed -> holds, linking, diff, order -> the plan
apply      the plan -> each operation re-checked, then written
```

- **Every phase returns an `Outcome`**: its value and the findings it made on the way. A finding
  never sets its own level; its code has a default severity and a fixed effect on the run, such
  as holding its node.
- **Compile is a walk.** Each object is validated, then checked, and a ref's rendered file is
  read next, as if it had been written where the ref stands, once every pass-through above the
  ref admits it.
- **A renderer is the one place config is parsed**: a scope of files in, one JSON value out, so
  the engine reads only JSON. The `none` renderer, which executes nothing, is an adapter behind
  the renderer port; the `renderer/none` kind is how a ref names it.
- **Only reading files, observing GitHub and applying reach outside**, through the ports.
  Everything else is pure, and a test runs it on plain values. Every adapter of a port, an in-memory one for tests included,
  runs the port's contract tests ([testing](contributing/testing.md#ports-fakes-and-contract-tests)).

## How a kind is written

**A kind's versions are its form; its logic is written once.** Each version line has a spec: that
line's fields and defaults, as a frozen pydantic model. The kind has one model, which its logic is
written against, and each line converts its spec to it. A line whose spec is the model needs no
converter.

```python
WIDGET = Kind(
    name="widget",
    role=Role.OBJECT,
    model=Widget,  # model.py: what every check and conversion below reads
    versions=(
        Version(line="0.1", spec=spec_0_1.WidgetSpec0_1, to_model=spec_0_1.to_model),
        Version(line="0.2", spec=spec_0_2.WidgetSpec0_2, to_model=spec_0_2.to_model),
        Version(line="0.3", spec=spec_0_2.WidgetSpec0_2, to_model=spec_0_2.to_model,
                accepts=...),  # 0.2's fields, taking a newer line of what it holds
    ),
)
```

- **Each spec is named for the version that introduced it**: `spec_0_2.py` holds `WidgetSpec0_2`
  and its sections, `WidgetGitHub0_2`, and its `to_model`. A later version that changes only what
  it accepts reuses that spec.
- **The model is a class of its own once a kind has a second spec**, in `model.py`, unversioned,
  so it can change as the logic needs while each frozen spec converts into it. Until then the
  kind's only spec is its model. Making it one is the only change to existing files a new version
  brings: the model moves to `model.py`, the logic reads it, and the first spec gains a
  `to_model`. From then on, adding a version only adds files.

- **A file is read by the line it names**, whatever its PATCH, with that line's defaults. A newer
  line than any the engine has is an error naming the schema the file needs.
- **The rules every kind shares are written once**, in the framework: the envelope, the handle a
  role needs, strictness, and no field a line doesn't define. A spec can't opt out: the catalogue
  refuses one that isn't strict, frozen and closed to unknown fields.
- **An object written inside another is held, not typed.** A version's spec marks each field with
  the kinds it holds, `Annotated[Many[Held], Holds("repository")]`, and the version says, for each
  such field by its path, which lines of each kind it accepts there:
  `accepts={"teams": {"team": ("0.1",)}}`. Only what a field holds directly is its holder's to
  restrict; what that holds is its own. The holder checks only that a held object is a mapping;
  the walk then checks it against its own kind and version, and against what its field accepts.
- **A kind's logic for a phase is a part**: a typed function field of `Parts`, which `Kind`
  extends. A part left out is a phase the kind takes no part in. A ref's implementation gives
  `locate`, the file it points at; a pass-through's gives `bounds`, its verdict on each object
  below it, given every pass-through of its kind above that object; `subtree_bounds`, its
  verdict across its own subtree, given the nodes held already; and `admits`, its verdict on a ref
  below it before it's fetched, so the phases that run them never name a policy.
- **An interface is a contract kind and its implementations.** The contract (`Role.CONTRACT`)
  holds the fields every implementation shares, and is never written itself. An implementation
  is named `<contract>/<name>`, extends the contract's spec and model, and says per line which
  contract line it implements. In the fields the contract defines, it accepts what that contract
  line does, which only the contract states. A holder accepts contract lines, so it takes every
  implementation of them, at any version of the implementation; it never names one itself.
- **A pass-through stands in place of its child** (`Role.PASS_THROUGH`), as a policy does: in a
  field, and as the object of a file a ref brings in, though not yet as a list entry holding a
  list, nor as the runner file's own object. It's checked as itself; its `child` is held as the
  position takes it, as if written there, and keeps that position in the tree, with the
  pass-throughs around it in `wrapped_by`, outermost first. The child's own `at` is where it's
  written, under the pass-through's `spec.child`. No holder names a pass-through in what it
  accepts.
- **Lists are tuples**, written `Many[T]`, so a model's own fields are immutable. A held object
  stays a mapping in its holder's model until the walk reads it into a model of its own.
- **A node kind** (`node=True`) makes a node of the tree, named by its handle under its holder's
  node; one that's a node only sometimes, as a repository's config is, says when with
  `node_when`, and one a ref brings in from a file of its own is a node whatever it holds. Every
  other object is content of the node it sits in. A finding is about the node whose
  file holds the object, since that node's writers can fix it.
- **A released line never changes what it accepts**, its model's or a shared type's: a change is a
  new line. Its snapshot holds what its schema shows of that
  ([testing.md](contributing/testing.md#snapshots)).
- **The catalogue is the one list of kinds.** `Catalogue.build` compiles every line and refuses a
  kind declared wrongly when it's built, before anything runs. A test builds its own catalogue from
  just the kinds it needs.

## How a GitHub object is written

**A GitHub object type models GitHub, not config.** Each object treepos writes, such as a team or
a team's member, has a package in `github/` holding pure parts, each in a file of its own:

- **Its model**: plain frozen data in GitHub's shape, with GitHub's field names and IDs. A kind's
  `desired` part turns config into these models, so a kind never knows GitHub's API.
- **Its diff**: from a desired model and the live one, or its absence, the operations that make
  GitHub match, each carrying the live values it read, so apply can check nothing changed since.
- **Its operations**: what a plan holds, such as `CreateTeam` or `UpdateTeam`, as data.
- **Its order**: what each operation needs and provides, keys naming their type such as a parent
  team's `("team", slug)`, so the plan makes a parent before its children, or a team before its
  members, and how the live objects nobody declares are removed. What it's **within**, such as a
  child team's parent, is what GitHub removes it with, so the phase removes only the outermost.
- **How a plan writes each operation**: its `op`, its target as GitHub names it, what apply checks
  is still live first, and what it changes, so the plan format names no type.
- **How apply reads each one back**, refusing one that isn't the type's, and **its precondition**:
  why it can't be written against the live objects now, re-checked just before each write.
- **What GitHub changes on its own** when the plan renames something of any type, such as a child
  team that follows its parent's rename, so the diff plans no change GitHub has already made.
- **Its clash**: why a wanted object can't have the name it wants, such as a repo's another repo
  has, which holds the node that wants it; and **its notice**, what a pairing is worth telling
  whoever reads the plan, such as a claim.
- **What GitHub makes alongside** an operation run as an account, such as a team's creator, made
  its maintainer, which the plan then changes or removes like anything else live.

**Every read and write goes through a reader and a writer for the object type**, two generic
protocols in `ports/github.py` that each type fills in with its own models and operations:
`Reader[Team]` reads an org's teams, and `Writer[TeamOperation]` runs one team operation. So a
phase names only the generic protocols, never a team, as the layers require.

- **The pipeline builds them and hands each phase only what it may use**: observe and apply's
  re-reads get readers, and only apply gets writers. Planning holds no writer, so it can't write,
  and a plan is data before anything runs it.
- **Each type's reader and writer have two implementations**, in `adapters/`: the real one, over
  GitHub's API, and an in-memory GitHub that keeps GitHub's rules (an owner deleting a team
  deletes its children too, say). Tests use it; `plan --live-state` reads it from a file in place
  of live GitHub, and `apply --live-state` writes it back, where `apply` otherwise writes live
  GitHub through the real ones; and the dry run rehearses a plan on it. Both
  run the type's contract suite, the real one against a sandbox org where one is set, so the
  in-memory GitHub can't drift from GitHub.

## What belongs to the phases

What's the same for every object is a phase's, never repeated in a kind or an object type: holding
a broken subtree, matching renames by `previously`, fields left unmanaged, and what happens to a
live object nobody declares. A phase also checks what a kind or object type gives it, so a bug in
one is reported as that type's.

## The layers

Each layer imports only from the layers below it, and import-linter fails the build on an import
that points the wrong way. Its contracts, in [pyproject.toml](../pyproject.toml), are the
authority; this table says what each layer holds.

| Layer | Holds |
|---|---|
| `cli` | The command line: arguments, running the pipeline, reporting. It reaches phases and adapters only through the pipeline |
| `pipeline` | Each command: picks the adapters and the catalogue, and runs the phases in order, reaching the world through the `Services` it's given |
| `catalogue` | The list of every kind and object type the engine ships |
| `phases`, `adapters` | The phases' runners, and the outside world behind each port: files, renderers, GitHub, the simulator. Neither imports the other, and a phase never imports a kind or an object type |
| `kinds` | One package per kind: its versions' specs, its model, its logic. It may import the object types it produces |
| `github` | One package per GitHub object treepos writes: its model in GitHub's shape, its diff and its operations, all pure. It never imports a kind |
| `framework` | How a kind and an object type are declared, the interface each phase gives them, and the catalogue type |
| `ports` | The interfaces to the outside world: reading files, rendering them, and a reader and a writer for each GitHub object type |
| `core` | Values every layer shares: paths, versions, findings, JSON values |

A layer is a package even before it holds code, so where new code goes is never a question.
