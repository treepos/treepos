"""Keep the workflow templates' action pins in line with this repo's own workflows.

Dependabot updates the pins in .github/workflows, but it can't reach the templates a runner repo
is given (src/treepos/templates). So the release checks them (.github/workflows/release.yml),
and `sync` brings them in line in one command. A pin is the `<sha> # <version>` after an
action's name in a `uses:` line.

An action a template uses that no workflow here uses is left as it is, and isn't a failure. If
the workflows pin one action two ways, they disagree with each other: `check` fails and `sync`
refuses, since there's no one pin to copy.

Usage:
    python3 scripts/template_pins.py check   # fail, naming each template pin that differs
    python3 scripts/template_pins.py sync    # set those pins to the workflows', in place
"""

from __future__ import annotations

import re
import sys
from pathlib import Path

ROOT = Path(__file__).parent.parent
WORKFLOWS = Path(".github/workflows")
TEMPLATES = Path("src/treepos/templates")

_USES = re.compile(
    r"(?P<uses>\buses:\s+)(?P<action>[\w.-]+/[\w.-]+(?:/[\w./-]+)?)"
    r"@(?P<sha>[0-9a-f]{40}) # (?P<version>v\S+)"
)

Pin = tuple[str, str]  # the commit's SHA, and the version it's a comment for
Change = tuple[str, Pin, Pin]  # an action, the pin a template has, and the one it should


class WorkflowsDisagree(Exception):
    """The repo's own workflows pin one action more than one way."""


def _show(pin: Pin) -> str:
    return f"{pin[0]} # {pin[1]}"


def _workflow_pins(root: Path) -> dict[str, Pin]:
    found: dict[str, set[Pin]] = {}
    for path in (root / WORKFLOWS).glob("*.yml"):
        for use in _USES.finditer(path.read_text(encoding="utf-8")):
            found.setdefault(use["action"], set()).add((use["sha"], use["version"]))
    split = {action: pins for action, pins in found.items() if len(pins) > 1}
    if split:
        raise WorkflowsDisagree(
            "\n".join(
                f"{WORKFLOWS}: {action} is pinned as {' and as '.join(map(_show, sorted(pins)))}"
                for action, pins in sorted(split.items())
            )
        )
    return {action: next(iter(pins)) for action, pins in found.items()}


def _followed(text: str, ours: dict[str, Pin]) -> tuple[str, list[Change]]:
    """`text` with each action `ours` pins set to that pin, and each pin that changed."""
    changes: list[Change] = []

    def follow(use: re.Match[str]) -> str:
        has = (use["sha"], use["version"])
        pin = ours.get(use["action"], has)
        if pin != has:
            changes.append((use["action"], has, pin))
        return f"{use['uses']}{use['action']}@{pin[0]} # {pin[1]}"

    return _USES.sub(follow, text), changes


def _updates(root: Path) -> list[tuple[Path, str, list[Change]]]:
    """Each template that differs from the workflows, its text as it should be, and the changes."""
    ours = _workflow_pins(root)
    followed = [
        (path, *_followed(path.read_text(encoding="utf-8"), ours))
        for path in sorted((root / TEMPLATES).glob("*.yml"))
    ]
    return [(path, text, changes) for path, text, changes in followed if changes]


def check(root: Path) -> list[str]:
    """Every template pin that differs from the workflows'; empty when they agree."""
    return [
        f"{path.name} pins {action} as {_show(was)}, but .github/workflows pin it as {_show(now)}"
        for path, _, changes in _updates(root)
        for action, was, now in changes
    ]


def sync(root: Path) -> list[str]:
    """Set each template's pins to the workflows', and say what changed."""
    done: list[str] = []
    for path, text, changes in _updates(root):
        path.write_text(text, encoding="utf-8", newline="\n")
        done += [
            f"{path.name}: {action}: {_show(was)} -> {_show(now)}" for action, was, now in changes
        ]
    return done


def main(argv: list[str], root: Path = ROOT) -> int:
    try:
        match argv:
            case ["check"]:
                problems = check(root)
                for problem in problems:
                    print(problem, file=sys.stderr)
                return 1 if problems else 0
            case ["sync"]:
                print("\n".join(sync(root)) or "the templates already pin as the workflows do")
                return 0
            case _:
                print(__doc__, file=sys.stderr)
                return 2
    except WorkflowsDisagree as disagreement:
        print(disagreement, file=sys.stderr)
        return 1


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
