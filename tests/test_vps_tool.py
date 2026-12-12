"""tools/vps.py cards:只補 VPS 上缺的卡圖(以假的 Remote 取代 ssh)。"""
import importlib.util
import io
import tarfile
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parent.parent
_spec = importlib.util.spec_from_file_location("vps", ROOT / "tools" / "vps.py")
vps = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(vps)


class FakeRemote:
    """模擬 app 容器裡的卡圖目錄:列出檔名、解開 stdin 的 tar。"""
    target = "fake@vps"

    def __init__(self, files: dict[str, bytes]):
        self.files = dict(files)
        self.uploads: list[list[str]] = []

    def app(self, script: str, stdin: bytes | None = None) -> str:
        if script.startswith("tar -x"):
            assert vps.REMOTE_CARDS in script
            with tarfile.open(fileobj=io.BytesIO(stdin)) as tar:
                names = []
                for m in tar.getmembers():
                    assert "/" not in m.name and m.isfile()
                    self.files[m.name] = tar.extractfile(m).read()
                    names.append(m.name)
            self.uploads.append(names)
            return ""
        if script.startswith("find"):
            assert vps.REMOTE_CARDS in script
            return "".join(f"{n}\n" for n in sorted(self.files))
        raise AssertionError(f"未預期的遠端指令:{script}")


@pytest.fixture
def local(tmp_path, monkeypatch):
    d = tmp_path / "cards"
    d.mkdir()
    for name in ["FC-001.webp", "FC-002.webp", "FD-001.webp", "emblem.png"]:
        (d / name).write_bytes(f"local {name}".encode())
    monkeypatch.setattr(vps, "LOCAL_CARDS", d)
    return d


def run(remote, *argv):
    out = io.StringIO()
    code = vps.main(["cards", *argv], remote=remote, out=out)
    return code, out.getvalue()


def test_uploads_only_missing(local):
    remote = FakeRemote({"FC-001.webp": b"old 1", "emblem.png": b"old e"})
    code, out = run(remote)
    assert code == 0
    assert remote.uploads == [["FC-002.webp", "FD-001.webp"]]
    assert remote.files["FC-001.webp"] == b"old 1"           # 已有的不覆蓋
    assert remote.files["FD-001.webp"] == b"local FD-001.webp"
    assert "上傳 2 個檔案" in out and "FC-002.webp" in out and "FD-001.webp" in out
    assert "VPS 上共 4 個檔案" in out


def test_force_reuploads_named_cards(local):
    remote = FakeRemote({n: b"old" for n in ["FC-001.webp", "FC-002.webp", "FD-001.webp", "emblem.png"]})
    code, out = run(remote, "--force", "FC-001", "emblem.png")
    assert code == 0
    assert remote.uploads == [["FC-001.webp", "emblem.png"]]
    assert remote.files["FC-001.webp"] == b"local FC-001.webp"
    assert remote.files["FC-002.webp"] == b"old"


def test_already_synced(local):
    remote = FakeRemote({n: b"old" for n in ["FC-001.webp", "FC-002.webp", "FD-001.webp", "emblem.png"]})
    code, out = run(remote)
    assert code == 0
    assert remote.uploads == []
    assert "已經同步" in out and "4" in out


def test_never_deletes_extra_remote_files(local):
    remote = FakeRemote({"FC-999.webp": b"only on vps"})
    code, _ = run(remote)
    assert code == 0
    assert remote.files["FC-999.webp"] == b"only on vps"
    assert len(remote.files) == 5


def test_force_unknown_card_rejected_without_upload(local, capsys):
    remote = FakeRemote({})
    code, _ = run(remote, "--force", "FC-404")
    assert code == 1
    assert remote.uploads == []
    assert "FC-404" in capsys.readouterr().err


def test_no_local_images_rejected(tmp_path, monkeypatch, capsys):
    monkeypatch.setattr(vps, "LOCAL_CARDS", tmp_path / "missing")
    remote = FakeRemote({})
    code, _ = run(remote)
    assert code == 1
    assert remote.uploads == []
    assert "本機沒有卡圖" in capsys.readouterr().err


def test_remote_error_reported(local, capsys):
    class Broken(FakeRemote):
        def app(self, script, stdin=None):
            raise vps.RemoteError("connection refused")
    code, _ = run(Broken({}))
    assert code == 1
    assert "connection refused" in capsys.readouterr().err


def test_ssh_command_uses_batch_mode_and_deploy_dir():
    r = vps.Remote("dev@dev-vps", "/opt/devil-children")
    cmd = r.command(["exec", "-T", "app", "sh", "-c", "ls"])
    assert cmd[:4] == ["ssh", "-o", "BatchMode=yes", "dev@dev-vps"]
    assert cmd[4].startswith("cd /opt/devil-children && docker compose exec -T app sh -c ")
