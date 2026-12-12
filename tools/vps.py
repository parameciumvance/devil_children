"""正式站維運腳本(docker-deployment「卡圖同步」):在本機執行,經 ssh 操作 VPS 部署目錄的 compose 服務。

  python tools/vps.py cards [--force 卡號 ...]
      把本機 frontend/assets/cards/ 有、VPS 上沒有的卡圖上傳到 app 容器的 volume;
      --force 的卡覆蓋重傳(換圖時用)。只存在於 VPS 的檔案不刪除,也不重啟容器。

- ssh 目標取 DEVIL_VPS(預設 dev@dev-vps),部署目錄取 DEVIL_VPS_DIR(預設 /opt/devil-children)。
- 檔案打成 tar,從 ssh 的 stdin 串流進 app 容器(docker compose exec -T app)解開,VPS 上不留暫存檔。
- ssh 以 BatchMode 執行:不會停下來等密碼或主機金鑰確認(那會吃掉串流的資料);第一次連新主機時先手動 ssh 一次。
"""

from __future__ import annotations

import argparse
import io
import os
import shlex
import subprocess
import sys
import tarfile
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
LOCAL_CARDS = ROOT / "frontend/assets/cards"
REMOTE_CARDS = "/app/frontend/assets/cards"

DEFAULT_TARGET = "dev@dev-vps"
DEFAULT_DIR = "/opt/devil-children"


class RemoteError(Exception):
    pass


class Remote:
    """VPS 部署目錄裡的 docker compose;所有遠端指令都經過這裡(測試以假的取代)。"""

    def __init__(self, target: str, deploy_dir: str):
        self.target, self.deploy_dir = target, deploy_dir

    def command(self, compose_args: list[str]) -> list[str]:
        inner = f"cd {shlex.quote(self.deploy_dir)} && docker compose {shlex.join(compose_args)}"
        return ["ssh", "-o", "BatchMode=yes", self.target, inner]

    def app(self, script: str, stdin: bytes | None = None) -> str:
        """在 app 容器裡以 sh 執行。"""
        p = subprocess.run(self.command(["exec", "-T", "app", "sh", "-c", script]),
                           input=stdin if stdin is not None else b"", capture_output=True)
        if p.returncode != 0:
            raise RemoteError(p.stderr.decode(errors="replace").strip() or f"結束碼 {p.returncode}")
        return p.stdout.decode(errors="replace")


def local_files() -> dict[str, Path]:
    if not LOCAL_CARDS.is_dir():
        return {}
    return {f.name: f for f in sorted(LOCAL_CARDS.iterdir()) if f.is_file() and not f.name.startswith(".")}


def remote_names(remote: Remote) -> set[str]:
    out = remote.app(f"find {REMOTE_CARDS} -maxdepth 1 -type f -exec basename {{}} \\;")
    return {line.strip() for line in out.splitlines() if line.strip()}


def card_tar(files: list[Path]) -> bytes:
    buf = io.BytesIO()
    with tarfile.open(fileobj=buf, mode="w") as tar:
        for f in files:
            info = tarfile.TarInfo(f.name)
            info.size, info.mode, info.mtime = f.stat().st_size, 0o644, int(time.time())
            with f.open("rb") as fh:
                tar.addfile(info, fh)
    return buf.getvalue()


def _resolve_force(force: list[str], local: dict[str, Path]) -> tuple[set[str], list[str]]:
    """--force 可寫卡號(FC-001)或檔名(emblem.png)。"""
    by_stem = {f.stem: name for name, f in local.items()}
    names, unknown = set(), []
    for item in force:
        name = item if item in local else by_stem.get(item)
        if name is None:
            unknown.append(item)
        else:
            names.add(name)
    return names, unknown


def cmd_cards(remote: Remote, force: list[str], out) -> int:
    local = local_files()
    if not local:
        print(f"本機沒有卡圖:{LOCAL_CARDS}(先執行 tools/sync_card_images.py)", file=sys.stderr)
        return 1
    forced, unknown = _resolve_force(force, local)
    if unknown:
        print(f"本機沒有這些卡圖:{'、'.join(unknown)}", file=sys.stderr)
        return 1
    have = remote_names(remote)
    upload = [f for name, f in local.items() if name not in have or name in forced]
    if not upload:
        print(f"已經同步:VPS 上已有本機全部 {len(local)} 個檔案", file=out)
        return 0
    print(f"上傳 {len(upload)} 個檔案:{'、'.join(f.name for f in upload)}", file=out)
    remote.app(f"tar -x --no-same-owner -C {REMOTE_CARDS}", stdin=card_tar(upload))
    print(f"完成:VPS 上共 {len(remote_names(remote))} 個檔案", file=out)
    return 0


def main(argv: list[str] | None = None, remote: Remote | None = None, out=None) -> int:
    parser = argparse.ArgumentParser(prog="tools/vps.py", description="正式站維運(經 ssh 操作 VPS)")
    sub = parser.add_subparsers(dest="cmd", required=True)
    p_cards = sub.add_parser("cards", help="只上傳 VPS 上沒有的卡圖")
    p_cards.add_argument("--force", nargs="+", default=[], metavar="卡號", help="覆蓋重傳這些卡(換圖時用)")
    args = parser.parse_args(argv)

    out = out or sys.stdout
    remote = remote or Remote(os.environ.get("DEVIL_VPS", DEFAULT_TARGET), os.environ.get("DEVIL_VPS_DIR", DEFAULT_DIR))
    try:
        return cmd_cards(remote, args.force, out)
    except RemoteError as exc:
        print(f"遠端指令失敗({remote.target}):{exc}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    sys.exit(main())
