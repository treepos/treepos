"""An account ID: GitHub's numeric `id` for a user, unique on its host and never reused.

Bindings are by ID, so a recycled username can't inherit anything.
"""

from typing import Annotated

from pydantic import Field

type AccountId = Annotated[int, Field(ge=1)]
