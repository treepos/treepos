# Docstrings and comments

What a docstring or comment says, and when it changes. It applies two
[principles](principles.md#solid-and-dry) to comments: each fact has one home, and dependencies
point down.

## What one says

- **What its code does and promises, and why, true whoever calls it.** A docstring is the code's
  interface: what it gives, what a caller may rely on and what it leaves out, with what the name
  and types don't already say. A comment in a body says why the code is as it is, where the code
  can't say it. Neither walks through how the code works.
- **It names only what its code may know**: its own code, the layers below, and the world it
  reaches. Under `src/`, that's its layer's *May know* in
  [the layers](../architecture.md#the-layers), and what the layers below it hold. An example may
  be any object of GitHub's or of config's, such as "an org's members", since it names no code.
  It never names which code uses it, nor a sibling it doesn't import. Where its layer's *May know*
  names its users in general, as a port knows what a phase asks of the world, it may too, never
  which one does what. Ask whether the sentence would stay true if every caller changed.
- **A caller's need is said as this code's promise:**

  ```python
  # Names its caller:
  """Reads skip the cache, since apply checks each value again before it writes."""
  # States the promise instead:
  """Reads skip the cache, so each returns the live value."""
  ```

  Where only the caller's need explains the code and no promise of its own can say it, the reason
  belongs in the caller's docstring: move it there, unless the caller already says it.
- **Each fact once.** A comment doesn't repeat what its code, name or types say, and doesn't
  restate a fact another module or doc owns: it names the module, or links the doc. No code is
  left commented out.
- **Short.** A one-line summary, then only the detail a reader needs to use the code right.
- **True now.** It never says what the code used to do, or what bug a change fixed:
  [git holds that](principles.md#beyond-solid). Why the code must be as it is stays, told not as
  what once went wrong but as what would go wrong without it.

Keep what only a comment can hold: the reason for a `noqa` or `type: ignore`, an invariant the
types can't express, and a link to the doc that owns a fact.

Tests and scripts sit above `src/` and may name anything in it, but never which hook, job or
code runs them; how to run one, such as a usage line, is its interface. What a test's docstring
holds is in [testing.md](testing.md).

## When one changes

A docstring or comment changes when its own code's behaviour or promise changes, or when
something it names does. If a change to a caller makes a comment below it false, that comment
names its caller: rewrite it to state its own code's promise, rather than keep it in step.
