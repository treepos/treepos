"""A JSON value: what a renderer returns, and what the engine reads config as."""

type JSON = dict[str, JSON] | list[JSON] | str | int | float | bool | None
