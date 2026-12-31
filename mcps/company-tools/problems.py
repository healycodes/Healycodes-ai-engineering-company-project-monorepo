"""Every way in which a tool can say no. The codes are part of the contract: a client can decide with them."""

from __future__ import annotations

from enum import StrEnum

from fastmcp.tools.base import ToolResult


class Code(StrEnum):
    INSUFFICIENT_SCOPE = "INSUFFICIENT_SCOPE"  # the token is good, but it can't use this tool
    VALIDATION_ERROR = "VALIDATION_ERROR"  # an argument is missing, unknown or has a value that isn't allowed
    UNKNOWN_TOOL = "UNKNOWN_TOOL"
    INVENTORY_READ_ONLY = "INVENTORY_READ_ONLY"  # an attempt to change the inventory
    INCIDENT_NOT_FOUND = "INCIDENT_NOT_FOUND"
    INVALID_TRANSITION = "INVALID_TRANSITION"  # the lifecycle doesn't allow that change of status
    SERVICE_UNAVAILABLE = "SERVICE_UNAVAILABLE"  # Nexova's API doesn't answer. Trying again later can work
    INTERNAL_ERROR = "INTERNAL_ERROR"


class Problem(Exception):
    def __init__(self, code: Code, message: str) -> None:
        super().__init__(message)
        self.code, self.message = code, message

    def result(self) -> ToolResult:
        """An MCP tool error: the text for a model, and the code for a program."""
        return ToolResult(content=f"{self.code}: {self.message}", is_error=True,
                          structured_content={"error": {"code": self.code, "message": self.message}})
