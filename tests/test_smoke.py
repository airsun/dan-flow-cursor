"""Minimal smoke tests until tasks §7 integration tests land."""

from importlib.metadata import version


def test_package_version():
    assert version("danflow")


def test_capabilities_router_prefix():
    from danflow.routers.capabilities import router

    assert router.prefix == "/api"
