"""部署設定(docker-deployment):映像檔內容、compose、CI workflow 的關鍵條件。"""
from fnmatch import fnmatch
from pathlib import Path

import yaml

ROOT = Path(__file__).resolve().parent.parent


def _yaml(rel: str) -> dict:
    return yaml.safe_load((ROOT / rel).read_text(encoding="utf-8"))


def _on(workflow: dict) -> dict:
    # PyYAML 把 `on` 讀成布林值 True
    return workflow.get("on", workflow.get(True))


# ---- .dockerignore ----

def _ignore_patterns() -> list[str]:
    lines = (ROOT / ".dockerignore").read_text(encoding="utf-8").splitlines()
    return [ln.strip() for ln in lines if ln.strip() and not ln.startswith("#")]


def _ignored(path: str, patterns: list[str]) -> bool:
    """近似 Docker 的規則:樣式比對路徑本身或任一上層目錄;`**/` 可比對任意層。本檔不用 `!` 例外。"""
    assert not any(p.startswith("!") for p in patterns), "用了 ! 例外時要更新這個比對"
    parts = path.split("/")
    prefixes = ["/".join(parts[:i]) for i in range(1, len(parts) + 1)]
    for pat in patterns:
        pat = pat.rstrip("/")
        for pre in prefixes:
            if fnmatch(pre, pat) or (pat.startswith("**/") and fnmatch(pre.split("/")[-1], pat[3:])):
                return True
    return False


def test_dockerignore_keeps_what_the_image_needs():
    patterns = _ignore_patterns()
    needed = ["pyproject.toml", "requirements.lock", "src/devil/api/app.py", "src/devil/cards.py",
              "frontend/index.html", "frontend/app.js", "frontend/i18n/zh-TW.json", "frontend/i18n/languages.json",
              "data/cards.json", "data/cards.en.json", "data/decks/trial-heat.json"]
    for rel in needed:
        assert (ROOT / rel).exists(), rel
        assert not _ignored(rel, patterns), f"{rel} 被 .dockerignore 排除了"


def test_dockerignore_drops_card_images_and_dev_files():
    patterns = _ignore_patterns()
    for rel in ["frontend/assets/cards/FC-001.webp", "frontend/assets/cards/emblem.png", "card",
                "data/card_review.json", "tests/test_api.py", "tools/vps.py", "docs/x.md", "openspec/project.md",
                ".git/HEAD", ".venv/bin/python", ".env", "src/devil/__pycache__/x.pyc"]:
        assert _ignored(rel, patterns), f"{rel} 應該被 .dockerignore 排除"


def test_dockerfile_base_is_pinned_and_matches_ci_python():
    from_line = next(ln for ln in (ROOT / "Dockerfile").read_text(encoding="utf-8").splitlines() if ln.startswith("FROM "))
    assert from_line.startswith("FROM python:3.12-slim@sha256:")
    steps = _yaml(".github/workflows/test.yml")["jobs"]["test"]["steps"]
    setup = next(s for s in steps if s.get("uses", "").startswith("actions/setup-python@"))
    assert setup["with"]["python-version"] == "3.12"


# ---- docker-compose.yml ----

def test_compose_publishes_no_ports_and_enables_watchtower():
    services = _yaml("docker-compose.yml")["services"]
    assert set(services) == {"app", "cloudflared"}       # 不含 watchtower:沿用 gash 的
    for name, svc in services.items():
        assert "ports" not in svc, f"{name} 不可發布埠"
        assert "com.centurylinklabs.watchtower.enable=true" in svc["labels"]
        assert svc["restart"] == "unless-stopped"


def test_compose_app_mounts_cards_and_checks_meta():
    app = _yaml("docker-compose.yml")["services"]["app"]
    assert "card-assets:/app/frontend/assets/cards" in app["volumes"]
    assert "/api/meta" in " ".join(app["healthcheck"]["test"])


def test_compose_tunnel_token_is_required():
    env = _yaml("docker-compose.yml")["services"]["cloudflared"]["environment"]
    assert any(e.startswith("TUNNEL_TOKEN=${TUNNEL_TOKEN:?") for e in env)


# ---- CI ----

def _pinned(steps: list[dict]) -> None:
    for s in steps:
        if "uses" in s and not s["uses"].startswith("./"):
            ref = s["uses"].split("@", 1)[1]
            assert len(ref) == 40 and all(c in "0123456789abcdef" for c in ref), f"{s['uses']} 沒有釘 commit SHA"


def test_test_workflow_triggers_and_is_read_only():
    wf = _yaml(".github/workflows/test.yml")
    on = _on(wf)
    assert on["push"]["branches"] == ["main", "dev"]
    assert on["pull_request"]["branches"] == ["main", "dev"]
    assert "workflow_call" in on
    assert "tags" not in on["push"]
    assert wf["permissions"] == {"contents": "read"}
    steps = wf["jobs"]["test"]["steps"]
    _pinned(steps)
    runs = [s["run"] for s in steps if "run" in s]
    assert "pip install --require-hashes -r requirements-dev.lock" in runs
    assert any(r.startswith("pytest tests") and "-m" not in r for r in runs)   # 全套,不略過 slow


def test_deploy_workflow_only_on_version_tags_after_tests():
    wf = _yaml(".github/workflows/deploy.yml")
    assert _on(wf) == {"push": {"tags": ["v*"]}}
    assert wf["permissions"] == {}
    jobs = wf["jobs"]
    assert jobs["test"]["uses"] == "./.github/workflows/test.yml"
    build = jobs["build-and-push"]
    assert build["needs"] == "test"
    assert build["permissions"] == {"contents": "read", "packages": "write"}
    _pinned(build["steps"])
    push = next(s for s in build["steps"] if s.get("uses", "").startswith("docker/build-push-action@"))
    assert "DEVIL_VERSION=${{ github.ref_name }}" in push["with"]["build-args"]
    assert ":latest" in push["with"]["tags"] and ":${{ github.ref_name }}" in push["with"]["tags"]
