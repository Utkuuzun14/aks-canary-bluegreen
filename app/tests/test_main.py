import importlib
import sys
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

APP_DIR = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(APP_DIR))


@pytest.fixture
def make_client(monkeypatch):
    """Verilen ortam değişkenleriyle uygulamayı yeniden yükleyip test istemcisi döndürür."""

    def _make(**env):
        for key in ("APP_VERSION", "BASE_PATH", "ERROR_RATE", "EXTRA_LATENCY_MS", "RELEASE_NOTE"):
            monkeypatch.delenv(key, raising=False)
        for key, value in env.items():
            monkeypatch.setenv(key, value)
        # main modülü kendi metrik kayıt defterini kurduğu için yeniden yüklemek güvenli.
        if "main" in sys.modules:
            module = importlib.reload(sys.modules["main"])
        else:
            module = importlib.import_module("main")
        return TestClient(module.app), module

    return _make


def test_products_under_base_path(make_client):
    client, _ = make_client(APP_VERSION="abc1234", BASE_PATH="/canary")
    res = client.get("/canary/api/products")
    assert res.status_code == 200
    assert res.headers["X-App-Version"] == "abc1234"
    assert len(res.json()["products"]) == 4


def test_base_path_is_required_prefix(make_client):
    client, _ = make_client(BASE_PATH="/canary")
    assert client.get("/api/products").status_code == 404


def test_health_endpoints_stay_at_root(make_client):
    client, _ = make_client(BASE_PATH="/bluegreen")
    assert client.get("/healthz").status_code == 200
    assert client.get("/readyz").json()["status"] == "ready"


def test_error_rate_one_returns_500(make_client):
    client, _ = make_client(ERROR_RATE="1")
    res = client.get("/api/products")
    assert res.status_code == 500
    assert res.headers["X-App-Version"] == "dev"


def test_invalid_error_rate_falls_back_to_zero(make_client):
    client, module = make_client(ERROR_RATE="çok")
    assert module.ERROR_RATE == 0.0
    assert client.get("/api/products").status_code == 200


def test_error_rate_is_clamped(make_client):
    _, module = make_client(ERROR_RATE="5")
    assert module.ERROR_RATE == 1.0


def test_metrics_count_api_requests_with_status(make_client):
    client, _ = make_client(BASE_PATH="/canary")
    client.get("/canary/api/products")
    client.get("/canary/api/version")
    body = client.get("/metrics").text
    assert 'http_requests_total{route="/api/products",status="200"} 1.0' in body
    assert 'http_request_duration_seconds_bucket{le="0.005",route="/api/version"}' in body


def test_health_and_metrics_are_not_counted(make_client):
    client, _ = make_client()
    client.get("/healthz")
    client.get("/metrics")
    assert 'route="/healthz"' not in client.get("/metrics").text


def test_version_reports_release_note(make_client):
    client, _ = make_client(RELEASE_NOTE="yeni sürüm")
    assert client.get("/api/version").json()["release_note"] == "yeni sürüm"


def test_home_page_shows_version(make_client):
    client, _ = make_client(APP_VERSION="v42", BASE_PATH="/bluegreen")
    res = client.get("/bluegreen/")
    assert res.status_code == 200
    assert "v42" in res.text
