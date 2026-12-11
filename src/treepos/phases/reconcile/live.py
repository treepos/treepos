"""The live objects reconcile plans against."""

from collections.abc import Mapping
from typing import Any

type Live = Mapping[str, Mapping[str, Any]]  # the live objects of each type read, by address
