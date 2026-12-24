# Copyright 2025 Christophe Le Douarec
"""Unit tests for gitlabclient."""

import pytest
from aiohttp import web
from aiohttp.test_utils import TestServer

from platform_connectors import GitlabClient


def test_create_gitlab_client_with_empty_url() -> None:
    """GitLab client creation with invalid url must raise an exception."""
    with pytest.raises(ValueError, match="GitLab URL is invalid"):
        GitlabClient("", "token")


def test_create_gitlab_client_with_empty_token() -> None:
    """GitLab client creation with invalid token must raise an exception."""
    with pytest.raises(ValueError, match="GitLab token is invalid"):
        GitlabClient("http://test", "")


@pytest.mark.asyncio
async def test_projects_retries_the_right_pages() -> None:
    """A retried page request must keep its own page number.

    Every page after the first one fails once with a 503, so HttpClient
    retries it after a wait, while the other pages are requested in
    parallel.
    """
    requested: list[int] = []
    failed: set[int] = set()

    # aiohttp deprecates the handlers that are not coroutines.
    async def handle_projects(  # ruff: ignore[unused-async]
        request: web.Request,
    ) -> web.Response:
        page = int(request.query["page"])
        requested.append(page)
        if page > 1 and page not in failed:
            failed.add(page)
            return web.json_response([], status=503)
        return web.json_response([page], headers={"x-total-pages": "5"})

    app = web.Application()
    app.router.add_get("/api/v4/projects", handle_projects)
    server = TestServer(app)
    await server.start_server()
    try:
        async with GitlabClient(str(server.make_url("/")), "token") as gitlab:
            projects = await gitlab.projects()
    finally:
        await server.close()

    assert sorted(requested) == [1, 2, 2, 3, 3, 4, 4, 5, 5]
    assert projects == [1, 2, 3, 4, 5]
