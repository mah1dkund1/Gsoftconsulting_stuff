"""The API can serve the built React app under /app without disturbing its own routes."""
import pytest
from httpx import ASGITransport, AsyncClient

from app.main import create_app
from tests.fakes import FakePool


@pytest.fixture
def build(tmp_path):
    directory = tmp_path / "static"
    (directory / "assets").mkdir(parents=True)
    (directory / "index.html").write_text("<div id=root></div>", encoding="utf-8")
    (directory / "assets" / "main.js").write_text("console.log(1)", encoding="utf-8")
    (tmp_path / "secret.txt").write_text("do not serve", encoding="utf-8")
    return directory


def _client(settings, directory):
    app = create_app(settings, pool=FakePool(), frontend_dir=directory)
    return AsyncClient(transport=ASGITransport(app=app), base_url="http://test")


async def test_pages_and_assets_are_served(settings, build):
    async with _client(settings, build) as c:
        for path in ("/app/", "/app/login", "/app/tickets/5"):
            r = await c.get(path)
            assert r.status_code == 200 and "id=root" in r.text, path
        assert (await c.get("/app/assets/main.js")).text == "console.log(1)"
        assert (await c.get("/")).headers["location"] == "/app/"


async def test_path_traversal_does_not_leak_files(settings, build):
    async with _client(settings, build) as c:
        for path in ("/app/..%2Fsecret.txt", "/app/assets/..%2F..%2Fsecret.txt"):
            assert "do not serve" not in (await c.get(path)).text, path


async def test_without_a_build_only_the_api_exists(settings, tmp_path):
    async with _client(settings, tmp_path / "missing") as c:
        assert (await c.get("/app/")).status_code == 404
        assert (await c.get("/")).status_code == 404
