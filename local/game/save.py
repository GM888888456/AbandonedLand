"""本地存档：JSON 文件（saves/ 目录），带版本号与原子写入。

对应原版：本地玩家进度（关卡通关、铜钱、天书解锁、Inventory）。
设计要点：
- 每个存档槽位一个 JSON 文件（默认槽位 "default" -> saves/default.json）。
- 顶层含 version 字段；读取时校验版本，过新的存档拒绝读取，
  过旧的走 _migrate 迁移钩子（当前版本 1，预留升级路径）。
- 写入采用"临时文件 + os.replace"原子替换，避免写一半损坏存档。
- 仅标准库，完全离线。
"""
from __future__ import annotations

import json
import os
import re
import tempfile
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Optional

from .models import SAVE_VERSION, PlayerState

DEFAULT_SAVE_DIR = Path(__file__).resolve().parent.parent / "saves"
DEFAULT_SLOT = "default"
_SLOT_RE = re.compile(r"^[A-Za-z0-9_-]+$")


class SaveError(Exception):
    """存档不存在 / 损坏 / 版本不兼容。"""


class SaveManager:
    def __init__(self, directory: str | Path | None = None):
        self.dir = Path(directory) if directory else DEFAULT_SAVE_DIR

    def path_for(self, slot: str = DEFAULT_SLOT) -> Path:
        if not _SLOT_RE.match(slot):
            raise SaveError(f"非法存档槽位名: {slot!r}（仅允许字母/数字/_/-）")
        return self.dir / f"{slot}.json"

    def exists(self, slot: str = DEFAULT_SLOT) -> bool:
        return self.path_for(slot).exists()

    def list_slots(self) -> list[str]:
        if not self.dir.exists():
            return []
        return sorted(p.stem for p in self.dir.glob("*.json"))

    # ---------- 新游戏 / 保存 / 读取 ----------

    def new_game(
        self,
        name: str = "无名旅人",
        slot: str = DEFAULT_SLOT,
        starter_tianshu: Optional[list[str]] = None,
    ) -> PlayerState:
        """新游戏：初始化玩家并立即落盘。

        starter_tianshu 由调用方从配置传入（unlock 为 null 的初始天书），
        保持 save 模块与具体数据解耦。
        """
        player = PlayerState(name=name)
        if starter_tianshu:
            player.unlocked_tianshu = list(starter_tianshu)
        self.save(player, slot)
        return player

    def save(self, player: PlayerState, slot: str = DEFAULT_SLOT) -> Path:
        data = {
            "version": SAVE_VERSION,
            "saved_at": datetime.now(timezone.utc).isoformat(timespec="seconds"),
            "player": player.to_dict(),
        }
        self.dir.mkdir(parents=True, exist_ok=True)
        path = self.path_for(slot)
        # 原子写入：先写临时文件，再 os.replace 替换目标
        fd, tmp_name = tempfile.mkstemp(dir=str(self.dir), suffix=".tmp")
        try:
            with os.fdopen(fd, "w", encoding="utf-8") as fh:
                json.dump(data, fh, ensure_ascii=False, indent=2)
            os.replace(tmp_name, path)
        except OSError:
            try:
                os.unlink(tmp_name)
            except OSError:
                pass
            raise
        return path

    def load(self, slot: str = DEFAULT_SLOT) -> PlayerState:
        path = self.path_for(slot)
        if not path.exists():
            raise SaveError(f"存档不存在：{path}")
        try:
            data = json.loads(path.read_text(encoding="utf-8"))
        except (json.JSONDecodeError, UnicodeDecodeError, OSError) as exc:
            raise SaveError(f"存档已损坏，无法读取：{path}（{exc}）") from exc
        if not isinstance(data, dict) or "player" not in data:
            raise SaveError(f"存档格式不正确：{path}")
        version = data.get("version")
        if not isinstance(version, int):
            raise SaveError(f"存档缺少版本号字段：{path}")
        if version > SAVE_VERSION:
            raise SaveError(
                f"存档版本（v{version}）高于当前程序（v{SAVE_VERSION}），请升级游戏后再读取"
            )
        data = self._migrate(data, version)
        return PlayerState.from_dict(data["player"])

    def delete(self, slot: str = DEFAULT_SLOT) -> bool:
        path = self.path_for(slot)
        if path.exists():
            path.unlink()
            return True
        return False

    # ---------- 版本迁移 ----------

    def _migrate(self, data: dict[str, Any], version: int) -> dict[str, Any]:
        """旧版本存档升级钩子。

        当前只有 v1。未来不兼容变更时：
            if version < 2: data = self._migrate_v1_to_v2(data)
        PlayerState.from_dict 会忽略未知字段、为缺失字段补默认值，
        因此"只增不改"的字段演进天然向后兼容。
        """
        return data