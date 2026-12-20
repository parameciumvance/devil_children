"""更新內容(battle-ui「更新內容」)與發布前的檢查(docker-deployment「發布前檢查更新內容」)。"""
import json
import re
import subprocess
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
I18N = ROOT / "frontend" / "i18n"
LANGS = [lang["code"] for lang in json.loads((I18N / "languages.json").read_text(encoding="utf-8"))]
KINDS = {"new", "change", "fix"}


def releases(lang: str) -> list[dict]:
    data = json.loads((I18N / f"releases.{lang}.json").read_text(encoding="utf-8"))
    assert set(data) == {"releases"}
    return data["releases"]


def shape(lang: str) -> list[tuple]:
    """不需翻譯的部分。"""
    return [(r["version"], r["date"], "title" in r, [i["kind"] for i in r["items"]], [i["src"] for i in r.get("images", [])])
            for r in releases(lang)]


@pytest.mark.parametrize("lang", LANGS)
def test_releases_are_well_formed(lang):
    versions = []
    for r in releases(lang):
        assert {"version", "date", "items"} <= set(r) <= {"version", "date", "title", "images", "items"}, r
        m = re.fullmatch(r"v(\d+)\.(\d+)\.(\d+)", r["version"])
        assert m, r["version"]
        versions.append(tuple(map(int, m.groups())))
        assert re.fullmatch(r"\d{4}-\d{2}-\d{2}", r["date"]), r
        assert r["items"] or r.get("title"), r
        assert r.get("title", "x").strip(), r
        for item in r["items"]:
            assert set(item) == {"kind", "text"} and item["kind"] in KINDS and item["text"].strip(), item
        for image in r.get("images", []):
            assert set(image) == {"src", "alt"} and image["alt"].strip(), image
            assert image["src"].startswith("/") and (ROOT / "frontend" / image["src"][1:]).is_file(), image
    assert versions and versions == sorted(set(versions), reverse=True)        # 由新到舊、不重複


@pytest.mark.parametrize("lang", LANGS)
def test_releases_match_across_languages(lang):
    assert shape(lang) == shape("zh-TW")


def test_releases_are_translated():
    english = (I18N / "releases.en.json").read_text(encoding="utf-8")
    assert not re.search(r"[぀-ヿ㐀-鿿]", english)
    texts = [{i["text"] for r in releases(lang) for i in r["items"]} for lang in ("zh-TW", "ja")]
    assert not texts[0] & texts[1]


def check(tag: str, versions: list[str]) -> str | None:
    sys.path.insert(0, str(ROOT))
    from tools.release_notes import check as run
    return run(tag, [{"version": v} for v in versions])


def test_check_passes_for_the_latest_version():
    assert check("v1.2.0", ["v1.2.0", "v0.2.8"]) is None


def test_check_reports_a_missing_version():
    assert "缺少 v1.2.1" in check("v1.2.1", ["v1.2.0"])
    assert "缺少 v1.2.0" in check("v1.2.0", [])


def test_check_rejects_an_old_version():
    error = check("v0.2.8", ["v1.2.0", "v0.2.8"])
    assert "v0.2.8 不是最新一版" in error and "v1.2.0" in error


def test_command_line():
    def run(*args):
        return subprocess.run([sys.executable, "tools/release_notes.py", *args], cwd=ROOT, capture_output=True, text=True)
    assert run("check", releases("zh-TW")[0]["version"]).returncode == 0
    missing = run("check", "v999.0.0")
    assert missing.returncode == 1 and "v999.0.0" in missing.stderr
    assert run("bogus").returncode == 2


def test_deploy_checks_the_notes_before_building():
    text = (ROOT / ".github/workflows/deploy.yml").read_text(encoding="utf-8")
    assert text.index("tools/release_notes.py check") < text.index("docker/build-push-action")


def test_simplified_chinese_is_generated():
    sys.path.insert(0, str(ROOT))
    from tools.build_zh_cn import build
    assert build()[I18N / "releases.zh-CN.json"] == {"releases": releases("zh-CN")}
