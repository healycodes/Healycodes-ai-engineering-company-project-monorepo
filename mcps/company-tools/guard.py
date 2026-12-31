"""What happens around every tool: the permission before, and the record after."""

from __future__ import annotations

import json
import logging
import re
import time
import traceback
from collections.abc import Callable, Sequence

from fastmcp.exceptions import NotFoundError, ValidationError as ToolValidationError
from fastmcp.server.middleware import CallNext, Middleware, MiddlewareContext
from fastmcp.tools.base import Tool, ToolResult
from mcpauth.types import AuthInfo
from pydantic import ValidationError

from problems import Code, Problem

log = logging.getLogger("nexova.mcp")

READ_ONLY = ("The inventory is read-only here. Nothing was changed. Stock only changes with an entry or an exit order, "
             "which an employee registers in the backoffice.")
# How a client could try to write: a tool that doesn't exist, or fields that this one doesn't have.
INVENTORY_WORDS = re.compile(r"inventory|stock|asset|product", re.IGNORECASE)
WRITE_FIELDS = {"current_stock", "minimum_stock", "stock", "quantity", "name", "sku", "category", "assigned_to",
                "exit_type", "supplier", "unit_cost"}


def scope_of(tool: Tool) -> str:
    return next(tag for tag in tool.tags if ":" in tag)


def explain(error: ValidationError) -> str:
    """"status: Input should be 'open'..." without the value that came, which can have personal data."""
    return " ".join(f"{'.'.join(map(str, e['loc'])) or 'arguments'}: {e['msg'].rstrip('.')}." for e in error.errors())


class Guard(Middleware):
    def __init__(self, who: Callable[[], AuthInfo | None]) -> None:
        self._who = who  # the token that MCP Auth already checked

    async def on_list_tools(self, context: MiddlewareContext, call_next: CallNext) -> Sequence[Tool]:
        """Only the tools that this client can use."""
        who = self._who()
        return [tool for tool in await call_next(context) if who and scope_of(tool) in who.scopes]

    async def on_call_tool(self, context: MiddlewareContext, call_next: CallNext) -> ToolResult:
        name, arguments = context.message.name, context.message.arguments or {}
        start = time.perf_counter()
        try:
            await self._check(context, name, arguments)
            result = await call_next(context)
        except Exception as error:
            problem = self._as_problem(error, name)
            self._record(name, arguments, problem.code, start)
            return problem.result()
        self._record(name, arguments, "OK", start)
        return result

    async def _check(self, context: MiddlewareContext, name: str, arguments: dict) -> None:
        tool = await context.fastmcp_context.fastmcp.get_tool(name)
        if tool is None:
            if INVENTORY_WORDS.search(name):
                raise Problem(Code.INVENTORY_READ_ONLY, READ_ONLY)
            raise Problem(Code.UNKNOWN_TOOL, f"There is no tool called {name[:60]!r}. Ask for the list with tools/list.")
        who = self._who()
        if who is None or scope_of(tool) not in who.scopes:
            raise Problem(Code.INSUFFICIENT_SCOPE, f"{name} needs the scope {scope_of(tool)}, and this token doesn't have it.")
        if name == "query_inventory" and (
                arguments.get("operation", "read") != "read" or WRITE_FIELDS & {str(key).lower() for key in arguments}):
            raise Problem(Code.INVENTORY_READ_ONLY, READ_ONLY)

    @staticmethod
    def _as_problem(error: Exception, name: str) -> Problem:
        while error is not None:
            if isinstance(error, Problem):
                return error
            if isinstance(error, ValidationError):
                return Problem(Code.VALIDATION_ERROR, explain(error))
            if isinstance(error, ToolValidationError) and error.__cause__ is None:
                return Problem(Code.VALIDATION_ERROR, "The arguments are not valid. Look at the input schema of the tool.")
            if isinstance(error, NotFoundError):
                return Problem(Code.UNKNOWN_TOOL, "There is no tool with that name.")
            last, error = error, error.__cause__
        where = traceback.extract_tb(last.__traceback__)[-1]
        # The place and the kind of error. Its text can have data of a ticket.
        log.error("%s failed: %s at %s:%s", name[:60], type(last).__name__, where.name, where.lineno)
        return Problem(Code.INTERNAL_ERROR, "Something went wrong in this server. Nothing else is known.")

    def _record(self, tool: str, arguments: dict, result: str, start: float) -> None:
        """One line of JSON per call. The names of the arguments and never the values: a description can have personal data."""
        who = self._who()
        log.info(json.dumps({
            "event": "tool_call", "tool": tool[:60], "client": who.client_id if who else None, "subject": who.subject if who else None,
            "result": result, "milliseconds": round((time.perf_counter() - start) * 1000),
            "arguments": sorted(str(key)[:40] for key in arguments)[:20],
            **({"incident_id": arguments["incident_id"]} if isinstance(arguments.get("incident_id"), int) else {})}))
