"""鬼店：局外用铜钱购买天材地宝（属性/能力加成永久生效）。

对应原版：局外通过鬼店消耗战斗获得的铜钱购买各种天材地宝，
提升自身实力与特殊能力。购买的商品进入背包，效果经
models.aggregate_effects 汇总后影响战斗（生命/符咒/能量/铜钱/手牌/天书）。
"""
from __future__ import annotations

from typing import Any

from .config import GameConfig
from .models import PlayerState


class Shop:
    """鬼店。库存与限购来自 data/items.json + data/shop.json。"""

    def __init__(self, player: PlayerState, config: GameConfig):
        self.player = player
        self.config = config

    @property
    def shop_name(self) -> str:
        return self.config.shop_config.get("shop_name", "鬼店")

    @property
    def keeper_quote(self) -> str:
        return self.config.shop_config.get("keeper_quote", "")

    def stock(self) -> list[dict[str, Any]]:
        """当前在售商品（含限购剩余）。"""
        out: list[dict[str, Any]] = []
        for item_id in self.config.shop_stock_ids:
            item = self.config.item_defs.get(item_id)
            if item is None:
                continue
            bought = self.player.purchased.get(item_id, 0)
            limit = item.get("limit", 1)
            out.append(
                {
                    "id": item_id,
                    "name": item["name"],
                    "price": item["price"],
                    "limit": limit,
                    "bought": bought,
                    "left": max(0, limit - bought),
                    "realm": item.get("realm", "yang"),
                    "desc": item.get("desc", ""),
                    "effects": item.get("effects", {}),
                }
            )
        return out

    def buy(self, item_id: str) -> tuple[bool, str]:
        """购买一件天材地宝。返回 (是否成功, 提示信息)。"""
        item = self.config.item_defs.get(item_id)
        if item is None:
            return False, f"商品不存在：{item_id}"
        if item_id not in self.config.shop_stock_ids:
            return False, "鬼店没有这件商品"
        limit = item.get("limit", 1)
        bought = self.player.purchased.get(item_id, 0)
        if bought >= limit:
            return False, f"【{item['name']}】限购 {limit} 件，已买齐"
        price = item["price"]
        if self.player.copper < price:
            return False, f"铜钱不足（需 {price}，现有 {self.player.copper}）"
        self.player.copper -= price
        self.player.purchased[item_id] = bought + 1
        self.player.inventory[item_id] = self.player.inventory.get(item_id, 0) + 1
        return True, f"购得【{item['name']}】，花费 {price} 铜钱"