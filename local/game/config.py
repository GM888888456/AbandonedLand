"""静态数据加载：data/*.json -> 内存配置（只读、惰性加载、无副作用、离线）。"""
from __future__ import annotations

import json
from pathlib import Path
from typing import Any

DEFAULT_DATA_DIR = Path(__file__).resolve().parent.parent / "data"


class ConfigError(Exception):
    """配置文件缺失或格式错误。"""


class GameConfig:
    """加载并提供全部静态配置的只读访问。

    数据驱动设计：符咒池 / 天书技能 / 天材地宝 / 鬼店商品 / 关卡与敌人
    全部来自 data/*.json，移植到 iOS(SwiftUI)/HTML5 时可直接复用同一批 JSON。
    """

    def __init__(self, data_dir: str | Path | None = None):
        self._dir = Path(data_dir) if data_dir else DEFAULT_DATA_DIR
        self._cache: dict[str, Any] = {}
        self._index_cache: dict[str, Any] = {}

    # ---------- 底层加载 ----------

    def _load(self, name: str) -> Any:
        if name not in self._cache:
            path = self._dir / f"{name}.json"
            if not path.exists():
                raise ConfigError(f"缺少配置文件: {path}")
            try:
                with open(path, "r", encoding="utf-8") as fh:
                    self._cache[name] = json.load(fh)
            except json.JSONDecodeError as exc:
                raise ConfigError(f"配置文件 JSON 格式错误: {path}: {exc}") from exc
        return self._cache[name]

    # ---------- 符咒 ----------

    @property
    def talisman_data(self) -> dict[str, Any]:
        return self._load("talismans")

    @property
    def talismans(self) -> list[dict[str, Any]]:
        return self.talisman_data["talismans"]

    @property
    def quality_weights(self) -> dict[str, float]:
        """品质 -> 抽取权重（原版"不同品质"的数值化）。"""
        return {q: info["weight"] for q, info in self.talisman_data["qualities"].items()}

    @property
    def quality_names(self) -> dict[str, str]:
        return {q: info["name"] for q, info in self.talisman_data["qualities"].items()}

    @property
    def talisman_by_id(self) -> dict[str, dict[str, Any]]:
        if "talisman_by_id" not in self._index_cache:
            self._index_cache["talisman_by_id"] = {t["id"]: t for t in self.talismans}
        return self._index_cache["talisman_by_id"]

    # ---------- 天书 ----------

    @property
    def tianshu_skills(self) -> list[dict[str, Any]]:
        return self._load("tianshu")["skills"]

    @property
    def tianshu_by_id(self) -> dict[str, dict[str, Any]]:
        if "tianshu_by_id" not in self._index_cache:
            self._index_cache["tianshu_by_id"] = {s["id"]: s for s in self.tianshu_skills}
        return self._index_cache["tianshu_by_id"]

    # ---------- 天材地宝 / 鬼店 ----------

    @property
    def item_defs(self) -> dict[str, dict[str, Any]]:
        if "item_defs" not in self._index_cache:
            self._index_cache["item_defs"] = {
                i["id"]: i for i in self._load("items")["items"]
            }
        return self._index_cache["item_defs"]

    @property
    def shop_config(self) -> dict[str, Any]:
        return self._load("shop")

    @property
    def shop_stock_ids(self) -> list[str]:
        return self.shop_config["stock"]

    # ---------- 关卡 / 敌人 ----------

    @property
    def levels(self) -> list[dict[str, Any]]:
        return self._load("levels")["levels"]

    @property
    def enemy_defs(self) -> dict[str, dict[str, Any]]:
        return self._load("levels")["enemies"]

    @property
    def path_length(self) -> int:
        """战斗路线长度（敌人行进的格子数，到达即漏怪）。"""
        return self._load("levels").get("path_length", 24)

    def level_by_id(self, level_id: int) -> dict[str, Any]:
        for lv in self.levels:
            if lv["id"] == level_id:
                return lv
        raise ConfigError(f"关卡不存在: id={level_id}")