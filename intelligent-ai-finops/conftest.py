# Puts the finops app root on sys.path so `from backend.main import app` resolves when
# pytest is invoked from this directory (the backend is a package, not an installed dist).
import os
import sys

import pytest

sys.path.insert(0, os.path.dirname(__file__))

# Smoke tests run fully offline — no Model Serving, warehouse, or Lakebase calls.
os.environ.setdefault("FINOPS_DEMO_MODE", "true")


@pytest.fixture(autouse=True)
def _offline_model_service_discovery(monkeypatch):
    """Never let a test reach a real workspace for model-service discovery (ambient local
    Databricks auth would otherwise be picked up). Discovery "fails" -> None, the labelled
    configured-unverified path; tests that exercise discovery patch it themselves."""
    from backend import unitygateway as ug

    def _offline(*a, **k):
        raise RuntimeError("offline test: no workspace client")

    monkeypatch.setattr(ug, "_client", _offline)
    ug._DISCOVERY.clear()
    yield
    ug._DISCOVERY.clear()
