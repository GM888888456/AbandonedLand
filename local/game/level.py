"""关卡推进：解锁判定、胜/败结算、经验升级、天材地宝掉落（阴阳两界收集）。

对应原版：主线关卡推进（通关解锁下一关）；胜利掉铜钱与材料；
失败可重试；天书技能随进度解锁；阴阳两界收集天材地宝。
"""
from __future__ import annotations

from typing import Any

from .battle import CONSOLATION_RATE, Battle
from .config import GameConfig
from .models import PlayerState, aggregate_effects
from .tianshu import check_unlocks


def is_unlocked(level_def: dict[str, Any], player: PlayerState) -> bool:
    """关卡解锁：unlock_after 为空或已通关。"""
    prev = level_def.get("unlock_after")
    return prev is None or prev in player.levels_cleared


def unlocked_levels(config: GameConfig, player: PlayerState) -> list[dict[str, Any]]:
    return [lv for lv in config.levels if is_unlocked(lv, player)]


def newly_unlocked_levels(config: GameConfig, player: PlayerState, cleared_id: int) -> list[int]:
    """通关 cleared_id 后新解锁的关卡 id。"""
    return [
        lv["id"]
        for lv in config.levels
        if lv.get("unlock_after") == cleared_id and lv["id"] not in player.levels_cleared
    ]


def on_victory(
    player: PlayerState, level_def: dict[str, Any], battle: Battle, config: GameConfig
) -> dict[str, Any]:
    """胜利结算：铜钱（含掉落/加成）、经验、首通标记、材料掉落、天书解锁。

    直接修改 player 并返回结算报告（供 UI/演示打印）。
    """
    effects = aggregate_effects(player.inventory, config.item_defs)

    # 铜钱 = 击杀累计 * (场内增益) * (局外加成) + 关卡基础奖励
    copper = int(
        battle.copper_pending
        * (1 + battle.battle_copper_mult)
        * (1 + effects.copper_mult)
    )
    copper += level_def.get("copper_reward", 0)
    player.copper += copper
    player.total_kills += battle.kills
    player.total_battles += 1

    first_clear = level_def["id"] not in player.levels_cleared
    if first_clear:
        player.levels_cleared.append(level_def["id"])

    # 经验与升级（升级成长：生命上限 +10/级）
    xp = level_def.get("xp_reward", 0)
    player.xp += xp
    level_ups: list[int] = []
    from .models import xp_to_next

    while player.xp >= xp_to_next(player.level):
        player.xp -= xp_to_next(player.level)
        player.level += 1
        player.base_life += 10
        level_ups.append(player.level)

    # 天材地宝掉落（阴阳两界收集；用战斗 rng 保证可复现）
    drops: list[str] = []
    for entry in level_def.get("drops", []):
        if battle.rng.random() < entry["chance"]:
            item_id = entry["item"]
            player.inventory[item_id] = player.inventory.get(item_id, 0) + 1
            drops.append(item_id)

    # 天书解锁（等级/通关数条件）
    new_tianshu = check_unlocks(player, config.tianshu_skills)

    return {
        "copper": copper,
        "xp": xp,
        "first_clear": first_clear,
        "level_ups": level_ups,
        "drops": drops,
        "new_tianshu": new_tianshu,
        "unlocked_next": newly_unlocked_levels(config, player, level_def["id"]),
    }


def on_defeat(
    player: PlayerState, battle: Battle, config: GameConfig
) -> dict[str, Any]:
    """失败结算：无经验/掉落，仅回收部分铜钱（保底），可重试。"""
    effects = aggregate_effects(player.inventory, config.item_defs)
    consolation = int(
        battle.copper_pending * CONSOLATION_RATE * (1 + effects.copper_mult)
    )
    player.copper += consolation
    player.total_battles += 1
    return {"consolation": consolation}