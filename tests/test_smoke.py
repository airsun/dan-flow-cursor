"""Minimal smoke tests until tasks §7 integration tests land."""

from importlib.metadata import version


def test_package_version():
    assert version("danflow")


def test_capabilities_router_prefix():
    from danflow.routers.capabilities import router

    assert router.prefix == "/api"


def test_sync_routes_return_503_without_db():
    from fastapi.testclient import TestClient

    from danflow.app import create_app

    with TestClient(create_app()) as client:
        resp = client.post("/sync/handshake", json={"files": []})

    assert resp.status_code == 503
