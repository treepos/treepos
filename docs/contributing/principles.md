# Principles

The principles behind how code and docs are written, and what each one means for each. They
hold in any repo, so nothing here is specific to one: each repo's CONTRIBUTING.md has the rules
that apply them. Where no rule covers a case, do what these principles would decide.

**Docs are code.** They get the same care: one home for each fact, small files with one job,
review in the same pull request as the code, and a tool's check wherever a tool can check.

## SOLID and DRY

| Principle | In code | In docs |
|---|---|---|
| **DRY**: every piece of knowledge has one home | Each rule, constant, type or list is defined once, and everything else imports it. A value that code and docs both need lives in code, and the docs are generated from it or link to it | Each fact is stated in full once, in its owner, and every other page links to it. A summary elsewhere is one sentence and a link, never a copy of a value, default or list |
| **Single responsibility**: one reason to change | A module, class or function changes for one kind of event. A job that takes "and" to describe is two jobs | A page changes for one kind of event, which you can name in one line. A page that two events change is two pages |
| **Open for extension, closed for modification** | A new case is new code: an entry in a registry, an implementation of an interface, not one more branch in an `if` ladder | A new decision or question is a new file or section. An existing one is rewritten only when what it says stops being true |
| **Liskov substitution**: a subtype keeps its parent's promises | Every implementation of an interface keeps its contract, so a test's fake and the real adapter can stand in for each other. Run the same contract tests on both | Every page of a type follows that type's template, so a reader or tool that can use one can use them all |
| **Interface segregation**: depend only on what you use | Interfaces are small and focused: a caller sees only the methods it calls | Link to the section that owns a fact, never to a whole page for one line, and never quote it |
| **Dependency inversion**: depend on what's stable | Policy doesn't import detail: both depend on an interface the policy owns. Dependencies point toward what changes least, and a tool fails the build on one that points the wrong way. A docstring or comment points the same way: it names what its code uses, never which code uses it | Links point toward what changes least: a reference never links to the plan built on it, so changing the plan never breaks the reference |

## DRY is about knowledge, not text

Two pieces of code that look alike but change for different reasons aren't a duplicate, and
merging them couples two things that should move apart. Extract a shared piece when the copies
must stay in step, and otherwise wait for the third copy (the rule of three) to show what's
really shared. The same goes for docs: two pages that use the same words for different facts
are fine.

## GitHub's rules

treepos checks a rule of GitHub's itself only where a plan wouldn't otherwise show the problem:
where GitHub would take a write and do something else, or would refuse it only at apply, after the
plan was reviewed and merged.

- **A value's form is checked from what's declared alone**, never from the org's state or the
  account's permissions. The form is confirmed by GitHub's docs or a sandbox test, and checked once,
  where the value is declared.
- **What GitHub silently ignores is checked against the live state it depends on**, such as a
  setting the org's plan doesn't offer.
- **Anything else is left to GitHub**: permissions, state at apply time, and whatever already fails
  at plan, such as a value treepos only reads. Apply reports GitHub's refusal as `apply_error`, and
  where a run against the in-memory GitHub would otherwise pass what GitHub refuses, it refuses it
  too.
- **treepos's own rules aren't GitHub's**, and this doesn't bind them: its handles and plan format,
  break-glass owners, a value kept safe for a URL or a secret's lookup, and what it doesn't support
  yet. The plan file's read-back checks the plan format, not GitHub again.

## Beyond SOLID

- **Build what's needed now.** No option, layer or abstraction for a case nobody has yet.
- **Tests first.** State the behaviour as a test, watch it fail, then make it pass. A bug fix
  starts with a test that reproduces the bug.
- **Checks are defined once and run everywhere.** The same definition runs as a git hook and
  in CI, so "it passed locally" means it passes. When a doc and the tool that checks it
  disagree, fix whichever is wrong in the same commit.
- **A new check starts as a warning.** Record what it already finds in a baseline that only
  shrinks, and make it an error once the baseline is empty.
- **Generated content is never edited by hand.** Mark it as generated, and have a check fail
  when it's out of date.
- **Docs change with the code.** A change that makes a doc false fixes the doc in the same
  pull request.
- **Docs say what's true now.** Git holds the history. A doc never says what something used to
  be; why a choice was made, and what lost, belongs in a decision record.
- **Fail loudly.** No silent fallback: an error says what went wrong and what to do about it.
- **Names say what things mean**, in code, tests and headings: `a_child_is_never_wider`, not
  `test_3`.
- **When unsure, ask.** A decision that isn't yours to make goes to the person whose it is,
  with the options and a recommendation, rather than a guess.
