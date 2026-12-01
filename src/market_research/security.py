from collections.abc import Awaitable, Callable
from typing import Any

ToolHandler = Callable[..., Awaitable[Any]]


class ToolNotAllowedError(Exception):
    pass


class SecureToolRegistry:
    def __init__(self) -> None:
        self._tools: dict[str, ToolHandler] = {}

    def register(
        self,
        name: str,
        handler: ToolHandler,
    ) -> None:
        if name in self._tools:
            raise ValueError("Duplicate tool")

        self._tools[name] = handler

    async def execute(
        self,
        name: str,
        **kwargs: Any,
    ) -> Any:
        handler = self._tools.get(name)

        if handler is None:
            raise ToolNotAllowedError(f"Tool is not allowed: {name}")

        return await handler(**kwargs)
