"""Nexova's API, with only the calls that the tools need.

The token of the MCP client is never sent here: it was made for this server and not for the API.
This server has its own account in the API, a normal user.
"""

from __future__ import annotations

from typing import Any

import httpx

from problems import Code, Problem

TIMEOUT = 2.5  # seconds. Less than the 3 that the support agent waits
NOT_AVAILABLE = "Nexova's API is not available right now. Try again in a moment."


class CompanyApi:
    def __init__(self, url: str, email: str, password: str, transport: httpx.AsyncBaseTransport | None = None) -> None:
        self._http = httpx.AsyncClient(base_url=url, timeout=TIMEOUT, transport=transport)
        self._login = {"email": email, "password": password}
        self._token: str | None = None

    async def close(self) -> None:
        await self._http.aclose()

    # --- Incidents: read, create, and the status through its lifecycle endpoint

    async def get_incident(self, incident_id: int) -> dict:
        return await self._call("GET", f"/api/incidents/{incident_id}")

    async def get_imported_incident(self, ticket_id: str) -> dict:
        return await self._call("GET", f"/api/incidents/imported/{ticket_id}")

    async def list_incidents(self, **filters: str | None) -> list[dict]:
        return await self._call("GET", "/api/incidents", params={k: v for k, v in filters.items() if v})

    async def create_incident(self, **fields: str) -> dict:
        return await self._call("POST", "/api/incidents", json=fields)

    async def change_status(self, incident_id: int, status: str) -> dict:
        return await self._call("PATCH", f"/api/incidents/{incident_id}/status", json={"status": status})

    # --- Inventory: one GET. There is no method here to change it

    async def list_products(self, office: str | None) -> list[dict]:
        return await self._call("GET", "/inventory/products", params={"office": office} if office else None)

    # ---

    async def _call(self, method: str, path: str, **options: Any) -> Any:
        try:
            response = await self._send(method, path, **options)
            if response.status_code == 401:  # the session ended
                self._token = None
                response = await self._send(method, path, **options)
        except httpx.HTTPError as error:
            raise Problem(Code.SERVICE_UNAVAILABLE, NOT_AVAILABLE) from error
        if response.is_success:
            return response.json()
        raise self._problem(response)

    async def _send(self, method: str, path: str, **options: Any) -> httpx.Response:
        if self._token is None:
            login = await self._http.post("/auth/login", json=self._login)
            if not login.is_success:  # this server's own account is wrong, which isn't the client's fault
                raise Problem(Code.SERVICE_UNAVAILABLE, NOT_AVAILABLE)
            self._token = login.json()["access_token"]
        return await self._http.request(method, path, headers={"Authorization": f"Bearer {self._token}"}, **options)

    @staticmethod
    def _problem(response: httpx.Response) -> Problem:
        """The API writes its messages for people, so they are kept. Other errors don't say what happened inside."""
        try:
            detail = response.json()["detail"]
        except (ValueError, KeyError, TypeError):
            detail = None
        message = detail.get("message") if isinstance(detail, dict) else detail
        if response.status_code == 404 and message:
            return Problem(Code.INCIDENT_NOT_FOUND, message)
        if response.status_code == 400 and message:
            fields = {error["field"]: error["message"] for error in detail.get("errors", [])} if isinstance(detail, dict) else {}
            if response.request.url.path.endswith("/status") and fields.get("status") == message:
                return Problem(Code.INVALID_TRANSITION, message)
            return Problem(Code.VALIDATION_ERROR, " ".join(fields.values()) or message)
        return Problem(Code.SERVICE_UNAVAILABLE, NOT_AVAILABLE)
