"""GET /api/meta:服務資訊(版本號),也是容器的健康檢查。"""
from fastapi.testclient import TestClient

from devil.api.app import app


def test_meta_version_defaults_to_dev(monkeypatch):
    monkeypatch.delenv("DEVIL_VERSION", raising=False)
    r = TestClient(app).get("/api/meta")
    assert r.status_code == 200
    assert r.json() == {"version": "dev"}


def test_meta_version_from_env(monkeypatch):
    monkeypatch.setenv("DEVIL_VERSION", "v0.1.0")
    r = TestClient(app).get("/api/meta")
    assert r.status_code == 200
    assert r.json() == {"version": "v0.1.0"}


def test_meta_empty_env_means_dev(monkeypatch):
    monkeypatch.setenv("DEVIL_VERSION", "")
    assert TestClient(app).get("/api/meta").json() == {"version": "dev"}


def test_card_images_served_as_webp():
    """卡圖的 Content-Type 不依賴系統的 /etc/mime.types(production 映像檔沒有)。"""
    import mimetypes
    import devil.api.app  # noqa: F401 — 匯入時註冊
    assert mimetypes.guess_type("FC-001.webp")[0] == "image/webp"
