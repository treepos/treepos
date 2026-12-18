"""An account ID: GitHub's numeric `id` for a user, unique on GitHub and never reused.

Naming an account by ID means a recycled username can't inherit anything.
"""

from typing import Annotated

from pydantic import Field

type AccountId = Annotated[int, Field(ge=1)]
