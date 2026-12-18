# Architecture

How the CLI's code is cut. **Phases own the flow, kinds and GitHub object types own what's
particular to them, and the catalogue holds them.** A phase is a function from one value to the
next, and reads a kind only through the framework, so a new kind never changes a phase and a new
phase never edits every kind.

## The phases

```
compile    files -> each object validated, policies checked, refs rendered -> the built tree
desired    the built tree -> the GitHub objects it describes, each with its node, its settings' node
           and its former addresses, and whether it was built whole; what's barred, such as someone
           suspended; and each type only one node can want, such as an org's members
observe    GitHub -> each object type's live objects, by address, the org itself among them; a type
           it couldn't read is unknown
reconcile  desired + observed -> plan limits, holds, linking, diff, order -> the plan
verify     the plan + GitHub, read once -> why each operation may not be written now, if it may not
apply      the plan, as verified -> each operation written, with no read between
```

- **Every phase returns an `Outcome`**: its value and the findings it made on the way. A finding
  never sets its own level; its code has a default severity and a fixed effect on the run, such
  as holding its node.
- **Compile follows one rule.** The tree is read node by node from the top file, which holds the top
  object, in place or by a ref as any file may, once, after the run has signed in where it reads
  GitHub. Every policy above an object in its branch applies to it as it's read, filling what its
  file leaves unwritten and checking it, so a ref they refuse is never fetched. A ref's file is
  read in its place, as if written there. A policy's rules about its whole subtree, `required`
  and `distinct`, apply once the tree is read.
- **A renderer is the one place config is parsed**: a scope of files in, one JSON value out, so
  the engine reads only JSON. The `none` renderer, which executes nothing, is an adapter behind
  the renderer port; the `renderer/none` kind is how a ref names it.
- **Verify reads GitHub once, and apply then only writes.** Verify checks each operation the plan
  marks verified against that one read; the plan marks an operation unverified where its object, as
  the plan leaves it, comes from an earlier operation of the plan, moved by a rename or made by
  GitHub alongside a write, whose being applied is the evidence. Apply writes in order, skipping an
  operation verify refused or whose need wasn't applied. A write tried again and then refused is
  read back by its writer, as part of that write, to tell whether the first try was made.
  Import-linter keeps the order: apply may import verify, and verify may import reconcile's plan,
  never the other way.
- **Only reading files and secrets, observing GitHub, verifying and applying reach outside**,
  through the ports. Everything else is pure, and a test runs it on plain values. Every adapter of a
  port, an in-memory one for tests included, runs the port's contract tests
  ([testing](contributing/testing.md#ports-fakes-and-contract-tests)).

## How a kind is written

**A kind is its spec and its parts; its logic is written once, against the spec.** The spec is the
kind's fields and defaults, as a frozen pydantic model.

```python
WIDGET = Kind(
    name="widget",
    role=Role.OBJECT,
    spec=WidgetSpec,  # what every check below reads
    tree_check=tree_check,
)
```

- **Config has no version of its own**: the release the runner pins is its version, so an object
  carries none. Within a MAJOR a release only adds: a field, a kind, a value. A field it adds is
  optional and changes no file that leaves it out. Anything else, removing, renaming or tightening a
  field or changing a default, is breaking: it waits for a MAJOR, its commit is marked as
  [git.md](contributing/git.md#commit-messages) says, and its release notes say what to change.
  While MAJOR is 0, each MINOR counts as a MAJOR.
- **The rules every kind shares are written once**, in the framework: the envelope, the handle a
  role needs, strictness, and no field a spec doesn't define. A spec can't opt out: the catalogue
  refuses one that isn't strict, frozen and closed to unknown fields.
- **A list in config is of named things, of plain values, or of neither, and a repeat means what
  it can.** A list whose entries each have a handle is a mapping written as a list: a handle written
  twice is a `duplicate_entry` error, as a key written twice is, since which entry it names would
  be a guess. One written in place, such as a policy's rules, is a `Named[T]`, judged as its field
  is read; one a holder holds, such as a node's teams, may be refs, so the compile phase judges
  every holder's once its objects are built (`handles_once`), and no kind asks for it. A list of
  plain values, such as members or topics, is a `Set[T]`, or a `OneOrSet[T]` where one value may
  stand alone: a value written again means the same thing, so it's read once, with a
  `value_repeated` warning. That compares only what's written, type and value, since nothing
  earlier knows what a value means: values that are one only as their meaning makes them, such as
  `Old` and `old` as GitHub names, or a handle and its alias, are read once without a word by the
  code that knows. Any other list, such as a rule's checks, is a `Many[T]`, held as written.
- **An object written inside another is held, not typed.** A spec marks each field with the kinds
  it holds, `Annotated[Many[Held], Holds("repository")]`. The holder checks only that a held
  object is a mapping; the walk then checks it against its own kind, and that it's a kind its
  field holds.
- **A kind's logic for a phase is a part**: a typed function field of `Parts`, which `Kind`
  extends. A part left out is a phase the kind takes no part in. A ref's implementation gives
  `locate`, the file it points at and the renderer it names; a pass-through's gives `bounds`, each
  object below it as it ends up and its verdict on it, given the object as its file writes it and
  every pass-through of its kind above it, and `subtree_bounds`, its verdict across its own
  subtree, given the nodes held already, so the phases that run them never name a policy.
- **An interface is a contract kind and its implementations.** The contract (`Role.CONTRACT`)
  holds the fields every implementation shares, and is never written itself. An implementation
  is named `<contract>/<name>` and extends the contract's spec. A field holding a contract takes
  every implementation of it, and never names one itself, but as its default. What other code
  needs of any implementation, such as a member source's accounts, is a method the contract's
  spec declares and each implementation writes.
- **A pass-through stands in place of its child** (`Role.PASS_THROUGH`), as a policy does: in a
  field, and as the object of a file, though not yet as a list entry holding a list. It's checked
  as itself; its `child` is held as the position takes it, as if written there, and keeps that
  position in the tree, with the pass-throughs around it in `wrapped_by`, outermost first. The
  child's own `at` is where it's written, under the pass-through's `spec.child`. No field names a
  pass-through among the kinds it holds.
- **Lists are tuples**, written `Many[T]`, `Set[T]`, `OneOrSet[T]` or `Named[T]` as the rule on
  repeats above says, so a model's own fields are immutable. A held object stays a mapping in its
  holder's model until the walk reads it into a model of its own.
- **A union of plain types** is written `Annotated[str | int, one_of(TEXT, WHOLE_NUMBER)]`, so a
  value that's none of them is one problem in a config's words, not one per Python type.
- **A node kind** (`node=True`) makes a node of the tree, named by its handle under its holder's
  node; one that's a node only sometimes, as a repository's config is, says when with
  `node_when`, and one a ref brings in from a file of its own is a node whatever it holds. Every
  other object is content of the node it sits in. A finding is about the node whose
  file holds the object, since that node's writers can fix it.
- **The catalogue is the one list of kinds.** `Catalogue.build` compiles every kind and refuses one
  declared wrongly when it's built, before anything runs. A test builds its own catalogue from
  just the kinds it needs.

## How a GitHub object is written

**A GitHub object type models GitHub, not config.** Each object treepos reads or writes, such as a
team or a team's member, has a package in `github/` holding pure parts, each in a file of its own:

- **Its model**: plain frozen data in GitHub's shape, with GitHub's field names and IDs. A kind's
  `desired` part turns config into these models, so a kind never knows GitHub's API.
- **How a live one is read** (`as_read`): into the model from what an adapter read of it, as GitHub
  shows it, so what treepos means by a value is the type's, never the adapter's: a repo's marks
  from its custom property values, an org's mark properties from the property definitions it
  lists, or an org owner as a plain member of a team, whatever role GitHub lists them in. A live
  one that can't be read is an `Unreadable`, which is never read as absent.
- **Its diff**: from a desired model and the live one, or its absence, the operations that make
  GitHub match, each carrying the live values it read, so verify can check nothing changed since.
- **Its operations**: what a plan holds, such as `CreateTeam` or `UpdateTeam`, as data.
- **Its order**: what each operation needs and provides, keys naming their type such as a parent
  team's `("team", slug)`, so the plan makes a parent before its children, or a team before its
  members, and how the live objects nobody declares are removed. What it's **within**, such as a
  child team's parent, is what GitHub removes it with, so the phase removes only the outermost.
- **What it has to be as a parent**, while another of its type is within it: a parent team is closed.
- **How a plan writes each operation**: its `op`, its target as GitHub names it, what verify checks
  is still live, and what it changes, so the plan format names no type.
- **How apply reads each one back**, refusing one that isn't the type's, and **its precondition**:
  why it can't be written against the live objects now, checked once, before any write, by verify.
  An operation's `expect` comes from the live object as the plan read it, never from what an earlier
  operation of the plan leaves, so the plan's starting state is what it's checked against.
- **What GitHub changes on its own** when the plan renames something of any type, such as a child
  team that follows its parent's rename, so the diff plans no change GitHub has already made.
- **Whether a live one is managed**, some object's of the tree already, such as a repo the tree
  marks, so taking it over from that object waits while anything is held.
- **Its notice**: what a pairing is worth telling whoever reads the plan, such as a claim.
- **Its limits**: what the org doesn't offer a wanted object, given every live object, such as a
  wiki on a private repo when the org's live object says it's on GitHub Free, each setting an error,
  so nothing is silently unenforced. Nothing of that object is planned, nor what needs it, an error
  too, since only its author can say which half of what it asks for was meant; it's still paired, so
  its live object isn't removed.
- **What each wanted one owns already**, given the live ones, such as the repo its marks say is a
  declared repo's, whatever its name is now.
- **What it spares**: the live ones no plan removes, whoever declares them, such as the account
  the run reads as, or the runner repo, with a warning for the org where none is named or the tree
  doesn't declare it.
- **What GitHub makes alongside** an operation run as an account, such as a team's creator, made
  its maintainer, which the plan then changes or removes like anything else live.

**Every read and write goes through a reader and a writer for the object type**, two generic
protocols in `ports/github.py` that each type fills in with its own models and operations:
`Reader[Team]` reads an org's teams, and `Writer[TeamOperation]` runs one team operation. So a
phase names only the generic protocols, never a team, as the layers require.

- **Each adapter builds them, one of each type in its `tables.py`, and the pipeline hands each
  phase only what it may use**: observe and verify get readers, each wrapped so it gives
  its objects as their type reads them (`pipeline/managed.py`), and only apply gets writers.
  Planning holds no writer, so it can't write, and a plan is data before anything runs it.
- **Each type's reader and writer have two implementations**, in `adapters/`: the real one, over
  GitHub's API, and an in-memory GitHub that keeps GitHub's rules (an owner deleting a team
  deletes its children too, say). Tests use it; `plan --live-state` reads it from a file in place
  of live GitHub, and `apply --live-state` writes it back, where `apply` otherwise writes live
  GitHub through the real ones; and the dry run rehearses a plan on it. Neither imports the other,
  and both run the type's contract suite, the real one against a sandbox org where one is set, so
  the in-memory GitHub can't drift from GitHub.

## What belongs to the phases

**Whose a live object is comes first in reconcile**: before anything is paired, each type that was
read gives its wanted objects their own live ones, as the repo type reads each repo's owner and
handle from its marks (`github/repository/own.py`). From then on it's an object like any other that
may have one of its own: a changed name is then an error, never a second object, and no other
object can take it.

What's the same for every object is a phase's, never repeated in a kind or an object type: holding
a broken subtree, matching renames by `previously`, fields left unmanaged, and what happens to a
live object nobody declares, or that's barred, such as someone suspended. A phase also checks what a
kind or object type gives it, so a bug in one is reported as that type's.

## The layers

Each layer imports only from the layers below it, no package imports a sibling that imports it back,
and import-linter fails the build on an import that points the wrong way. Its contracts, in
[pyproject.toml](../pyproject.toml), are the authority on imports; this table says what each layer
holds, what it may know, and what it leaves to others, which no contract can check. An adapter may
import only the `github` modules its contract lists, each a shape GitHub gives or a rule GitHub
keeps, so a module of what treepos means by a value is refused until someone says which it is. A
layer may know something only if its job needs it: a rule known in two layers is written twice.

| Layer | Holds | May know | Leaves to others |
|---|---|---|---|
| `cli` | The command line: arguments, running the pipeline, reporting. It imports only the pipeline and core; only it parses arguments | Its flags, and how a result is shown: output, exit codes, the words that name a flag | What a command does, which is the pipeline's, and every rule of a kind, an object type or GitHub |
| `pipeline` | Each command: picks the adapters and the catalogue, and runs the phases in order, reaching the world through the `Services` it's given. A run signs in, then reads the tree: `sign_in` opens live state from the run's settings alone, the one stage that asks for a secret, and `tree` reads the tree once, from the top file, through the source it's given; neither imports the other | Which adapter fills each port, and the renderer kind each renderer is; the phases' order; where live state comes from; and the run's facts: the tree, its runner repo, the account | Anything particular to a kind or an object type: its name, keys, fields and rules; which object types an adapter reads and writes, which is the adapter's table; and how GitHub is signed in to |
| `catalogue` | The list of every kind and object type the engine ships | Each kind and object type, by name | What any of them does |
| `phases`, `adapters` | The phases' runners, and the outside world behind each port: files, renderers, GitHub, the simulator, and the host a run reads its secrets from. Neither imports the other, a phase never imports a kind or an object type, no adapter imports another or a kind, only the GitHub adapter imports GitHub's client libraries, and only the host's runs a program. The pipeline opens the GitHub adapter only through its one entry, `opened`, which signs in | A phase: what's the same for every kind and object type ([above](#what-belongs-to-the-phases)). An adapter: the world behind its port, such as GitHub's API, and the object types' models and operations it translates to, with values as GitHub shows them, and only GitHub's own rules | A phase: any one kind or object type, and the world, which it reaches through ports. An adapter: config, which is the kinds', treepos's own reading of a value, such as a repo's marks or which mark properties an org needs, which is the object type's, and a rule of GitHub's an object type writes, which it calls rather than writes again |
| `kinds` | One package per kind: its spec and its logic. It may import the object types it produces, and the forms of GitHub's values it takes | Config: its kind's fields and their rules, and what it produces | GitHub's own rules and its values' forms, which are the object types', and what's the same for every kind, which is the phases' |
| `github` | One package per GitHub object treepos reads or writes: its model in GitHub's shape, its diff and its operations, all pure; `type_names`, the name each is known by; and `values`, the forms of GitHub's values that no one object owns. It never imports a kind, a port or the tree's paths | GitHub's objects and rules: what each may be, how it changes, the order GitHub needs, the forms of its values, and how GitHub's API shows each, which both GitHub adapters share | Config's own fields and rules, which are the kinds'; how GitHub's API is called, which is the GitHub adapter's; and a writer's state |
| `framework` | How a kind and an object type are declared, the interface each phase gives them, and the catalogue type | How kinds and object types are declared and what a phase gives them, with none in mind | Any kind's or GitHub's own values and their rules |
| `ports` | The interfaces to the outside world: reading files, rendering them, reading secrets and signing in to GitHub with them as an account, and a reader and a writer for each GitHub object type | What a phase asks of the world, in the types of the layers below, and the one form a render's text takes, which the renderer port names | How any adapter does it, and any other file format |
| `core` | Values every layer shares: paths, findings, JSON values | Values every layer shares, and every finding code with its words and level, as the one list a runner's checks set levels on | When a code is raised, which is the layer's that raises it |

Where the code doesn't keep to this, the break is listed here until it's fixed. None is listed
today.

A layer is a package even before it holds code, so where new code goes is never a question.
