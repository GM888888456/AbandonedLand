"""天书系统：解锁判定、装备管理、战斗技能列表。

对应原版：局外的天书技能搭配；局内积攒元素能量后释放携带的天书。
"""
from __future__ import annotations

from typing import Any

from .models import PlayerState

MAX_EQUIPPED = 3  # 同时携带的天书技能数（对应原版"携带的各类天书"）


def unlock_condition_met(condition: Any, player: PlayerState) -> bool:
    """解锁条件：None=初始解锁；player_level=N；levels_cleared=N。"""
    if not condition:
        return True
    ctype = condition["type"]
    value = condition["value"]
    if ctype == "player_level":
        return player.level >= value
    if ctype == "levels_cleared":
        return len(player.levels_cleared) >= value
    return False


def check_unlocks(player: PlayerState, skill_defs: list[dict[str, Any]]) -> list[str]:
    """检查并登记新解锁的天书技能（胜利/升级后调用），返回新解锁 id 列表。"""
    newly: list[str] = []
    for skill in skill_defs:
        if skill["id"] in player.unlocked_tianshu:
            continue
        if unlock_condition_met(skill.get("unlock"), player):
            player.unlocked_tianshu.append(skill["id"])
            newly.append(skill["id"])
    if newly:
        equip_best_available(player, skill_defs)
    return newly


def equip_best_available(player: PlayerState, skill_defs: list[dict[str, Any]]) -> None:
    """按技能表顺序把新解锁技能补进空装备栏（不覆盖玩家已有选择）。"""
    for skill in skill_defs:
        if len(player.equipped_tianshu) >= MAX_EQUIPPED:
            break
        sid = skill["id"]
        if sid in player.unlocked_tianshu and sid not in player.equipped_tianshu:
            player.equipped_tianshu.append(sid)


def equip(player: PlayerState, skill_id: str, skill_defs: list[dict[str, Any]]) -> tuple[bool, str]:
    name = next((s["name"] for s in skill_defs if s["id"] == skill_id), skill_id)
    if skill_id not in player.unlocked_tianshu:
        return False, f"【{name}】尚未解锁"
    if skill_id in player.equipped_tianshu:
        return False, f"【{name}】已装备"
    if len(player.equipped_tianshu) >= MAX_EQUIPPED:
        return False, f"装备栏已满（最多 {MAX_EQUIPPED} 本），请先卸下"
    player.equipped_tianshu.append(skill_id)
    return True, f"装备【{name}】"


def unequip(player: PlayerState, skill_id: str) -> tuple[bool, str]:
    if skill_id not in player.equipped_tianshu:
        return False, "该天书未装备"
    player.equipped_tianshu.remove(skill_id)
    return True, "已卸下"


def equipped_skill_defs(
    player: PlayerState, skill_defs: list[dict[str, Any]]
) -> list[dict[str, Any]]:
    """按装备顺序返回技能定义（战斗中可发动的技能）。"""
    by_id = {s["id"]: s for s in skill_defs}
    return [by_id[sid] for sid in player.equipped_tianshu if sid in by_id]