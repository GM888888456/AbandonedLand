"""《遗弃之地》本地版 —— 数据模型。

所有运行时数据结构集中在此，均可与 dict 互转（JSON 存档）。
对应原版：玩家进度（等级 / 铜钱 / 天书解锁 / 背包 / 关卡进度）。
"""
from __future__ import annotations

from dataclasses import asdict, dataclass, field, fields
from typing import Any

#: 存档格式版本号。不兼容变更时 +1，并在 save.py 中提供迁移逻辑。
SAVE_VERSION = 1

#: 升级所需经验 = 100 * 当前等级
def xp_to_next(level: int) -> int:
    return 100 * level


@dataclass
class ItemEffects:
    """天材地宝提供的数值效果（全部按叠加计算：固定值相加、百分比相加）。"""

    hp_add: int = 0          # 生命上限加成
    atk_mult: float = 0.0    # 符咒伤害加成（0.10 = +10%）
    energy_mult: float = 0.0  # 元素能量获取加成
    copper_mult: float = 0.0  # 铜钱获取加成
    hand_add: int = 0        # 手牌上限加成
    skill_mult: float = 0.0  # 天书技能威力加成

    def merged(self, other: "ItemEffects") -> "ItemEffects":
        """两个效果集相加（乘法区域做加法叠加，避免乘区爆炸）。"""
        return ItemEffects(
            hp_add=self.hp_add + other.hp_add,
            atk_mult=round(self.atk_mult + other.atk_mult, 6),
            energy_mult=round(self.energy_mult + other.energy_mult, 6),
            copper_mult=round(self.copper_mult + other.copper_mult, 6),
            hand_add=self.hand_add + other.hand_add,
            skill_mult=round(self.skill_mult + other.skill_mult, 6),
        )


def effects_for_item(item_def: dict[str, Any], count: int = 1) -> ItemEffects:
    """单个天材地宝定义 -> 数量放大后的效果集。"""
    eff = item_def.get("effects", {})
    return ItemEffects(
        hp_add=int(eff.get("hp_add", 0)) * count,
        atk_mult=float(eff.get("atk_mult", 0.0)) * count,
        energy_mult=float(eff.get("energy_mult", 0.0)) * count,
        copper_mult=float(eff.get("copper_mult", 0.0)) * count,
        hand_add=int(eff.get("hand_add", 0)) * count,
        skill_mult=float(eff.get("skill_mult", 0.0)) * count,
    )


def aggregate_effects(
    inventory: dict[str, int], item_defs: dict[str, dict[str, Any]]
) -> ItemEffects:
    """背包中所有天材地宝的效果汇总（鬼店购买与两界掉落共用同一加成来源）。"""
    total = ItemEffects()
    for item_id, count in inventory.items():
        if count <= 0:
            continue
        item_def = item_defs.get(item_id)
        if item_def is None:
            continue  # 存档里出现未知物品时静默忽略（前向兼容）
        total = total.merged(effects_for_item(item_def, count))
    return total


@dataclass
class PlayerState:
    """玩家存档数据（对应原版局外养成进度）。"""

    name: str = "无名旅人"
    level: int = 1
    xp: int = 0
    copper: int = 120                      # 铜钱（鬼店货币）
    base_life: int = 100                   # 基础生命上限（升级/天材地宝再叠加）
    levels_cleared: list[int] = field(default_factory=list)   # 已通关关卡 id
    unlocked_tianshu: list[str] = field(default_factory=list)  # 已解锁天书技能 id
    equipped_tianshu: list[str] = field(default_factory=list)  # 已装备（影响战斗）
    inventory: dict[str, int] = field(default_factory=dict)    # 天材地宝背包 id->数量
    purchased: dict[str, int] = field(default_factory=dict)    # 鬼店限购计数 id->已购
    total_kills: int = 0
    total_battles: int = 0

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> "PlayerState":
        """从存档 dict 还原；忽略未知字段（旧版本存档兼容）。"""
        known = {f.name for f in fields(cls)}
        return cls(**{k: v for k, v in data.items() if k in known})


@dataclass
class TalismanCard:
    """一张符咒手牌（关卡内随机获得，对应原版"随机符咒 + 手牌管理"）。"""

    uid: int
    talisman_id: str
    name: str
    element: str
    quality: str
    effect: dict[str, Any]


@dataclass
class Enemy:
    """战场上的一个敌人实例（沿路线推进，到达终点即漏怪）。"""

    uid: int
    type_id: str
    name: str
    hp: int
    max_hp: int
    speed: float        # 每回合推进格数
    dmg: int            # 漏怪时对玩家生命造成的损失
    energy_drop: int    # 击杀给予的元素能量
    copper_drop: int    # 击杀计入的铜钱（胜利后结算）
    pos: float = 0.0
    slow_turns: int = 0
    slow_value: float = 0.0
    freeze_turns: int = 0
    dead: bool = False