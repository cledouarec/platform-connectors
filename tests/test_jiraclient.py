# Copyright 2025 Christophe Le Douarec
"""Unit tests for jiraclient."""

import pytest
from aiohttp import web
from aiohttp.test_utils import TestServer

from platform_connectors import JiraClient


def test_create_jira_client_with_empty_url() -> None:
    """Jira client creation with invalid url must raise an exception."""
    with pytest.raises(ValueError, match="Jira URL is invalid"):
        JiraClient("", "user", "pass")


def test_create_jira_client_with_empty_username() -> None:
    """Jira client creation with invalid url must raise an exception."""
    with pytest.raises(ValueError, match="Jira username is invalid"):
        JiraClient("http://test", "", "pass")


def test_create_jira_client_with_empty_password() -> None:
    """Jira client creation with invalid password must raise an exception."""
    with pytest.raises(ValueError, match="Jira password is invalid"):
        JiraClient("http://test", "user", "")


@pytest.mark.asyncio
async def test_tickets_from_jql_retries_the_right_pages() -> None:
    """A retried page request must keep its own startAt.

    Every page after the first one fails once with a 503, so HttpClient
    retries it after a wait, while the other pages are requested in
    parallel.
    """
    requested: list[int] = []
    failed: set[int] = set()

    # aiohttp deprecates the handlers that are not coroutines.
    async def handle_search(  # ruff: ignore[unused-async]
        request: web.Request,
    ) -> web.Response:
        start_at = int(request.query["startAt"])
        requested.append(start_at)
        if start_at and start_at not in failed:
            failed.add(start_at)
            return web.json_response({}, status=503)
        return web.json_response({"total": 250, "issues": [start_at]})

    app = web.Application()
    app.router.add_get("/rest/api/3/search", handle_search)
    server = TestServer(app)
    await server.start_server()
    try:
        async with JiraClient(
            str(server.make_url("/")),
            "user",
            "pass",
        ) as jira:
            tickets = await jira.tickets_from_jql("project = TEST")
    finally:
        await server.close()

    assert sorted(requested) == [0, 100, 100, 200, 200]
    assert tickets == [0, 100, 200]
