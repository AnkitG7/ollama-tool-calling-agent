from typing import Any, Callable

# Import tool modules
from . import weather_tool

# List of registered tool modules
_tool_modules = [
    weather_tool,
]

# Export registry for the agent
TOOL_DEFINITIONS: list[dict[str, Any]] = [
    module.TOOL_DEFINITION for module in _tool_modules
]

TOOL_FUNCTIONS: dict[str, Callable[..., str]] = {
    module.TOOL_NAME: module.execute for module in _tool_modules
}
