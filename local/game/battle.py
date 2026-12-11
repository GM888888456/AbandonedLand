"""战斗结算：波次生成、敌人推进、符咒/天书释放、漏怪、胜负判定。

对应原版：横版策略塔防——敌人沿路线推进，玩家消耗符咒（手牌）与
元素能量（天书技能）阻挡；漏怪扣生命；胜利掉铜钱与材料，失败可重试。

实现为回合制自动结算（简化自原版的即时横版推进）：
  玩家阶段（出牌/发动天书，任意顺序） -> 结束回合 -> 敌人阶段（推进/漏怪）
  -> 波次补充 / 胜负判定 -> 能量积攒 + 抽牌。
"""
from __future__ import annotations

import random
from enum import Enum
from typing import Any, Optional

from .models import Enemy, ItemEffects, PlayerState, TalismanCard
from .talisman import Deck, Hand, build_deck

BASE_HAND_SIZE = 5      # 基础手牌上限（天材地宝可加）
DECK_SIZE = 14          # 一副牌数量
ENERGY_PER_ROUND = 10   # 每回合基础元素能量
MAX_ENERGY = 200        # 元素能量上限
CONSOLATION_RATE = 0.25  # 失败时可回收 25% 已获铜钱（"失败可重试"的保底）
MAX_ROUNDS = 999        # 安全上限，防止无限回合


class BattleStatus(Enum):
    RUNNING = "running"
    WON = "won"
    LOST = "lost"


class Battle:
    """一场关卡战斗的完整状态与结算逻辑。

    参数全部显式注入（关卡定义、敌人定义、玩家、效果汇总、符咒池、
    天书技能、rng、路线长度），便于测试与复现（random.Random(seed)）。
    """

    def __init__(
        self,
        level_def: dict[str, Any],
        enemy_defs: dict[str, dict[str, Any]],
        player: PlayerState,
        effects: ItemEffects,
        talisman_defs: list[dict[str, Any]],
        quality_weights: dict[str, float],
        skill_defs: list[dict[str, Any]],
        rng: random.Random,
        path_length: int = 24,
    ):
        self.level = level_def
        self.player = player
        self.effects = effects
        self.rng = rng
        self.path_length = path_length
        self.enemy_defs = enemy_defs
        self.skill_defs = skill_defs

        self.status = BattleStatus.RUNNING
        self.round = 0
        self.waves = level_def["waves"]
        self.wave_idx = -1          # 已生成的波次（-1 = 尚未生成）
        self.enemies: list[Enemy] = []

        self.life_max = player.base_life + effects.hp_add
        self.life = self.life_max
        self.energy = 0
        self.copper_pending = 0     # 击杀累计铜钱（胜利结算时再乘加成）
        self.battle_copper_mult = 0.0  # 场内铜钱增益（如天书"财神赐福"）
        self.kills = 0
        self.leaks = 0
        self.log: list[str] = []
        self._burned_total = 0  # 手牌满导致的弃牌计数（回合末汇总打印）

        self._uid = 0
        self.deck = Deck(build_deck(rng, talisman_defs, quality_weights, DECK_SIZE))
        self.hand = Hand(BASE_HAND_SIZE + effects.hand_add)
        for _ in range(self.hand.limit):
            self._draw_card()

        self._spawn_next_wave()

    # ---------- 内部工具 ----------

    def _log(self, msg: str) -> None:
        self.log.append(msg)

    def _next_uid(self) -> int:
        self._uid += 1
        return self._uid

    def _draw_card(self) -> Optional[TalismanCard]:
        card = self.deck.draw(self.rng)
        if card is None:
            self._log("牌库与弃牌堆均已空，无法抽牌")
            return None
        if self.hand.add(card):
            return card
        # 手牌已满：转入弃牌堆（可回收），而非永久损失；计数由回合末汇总
        self.deck.discard(card)
        self._burned_total += 1
        return None

    def _spawn_next_wave(self) -> bool:
        if self.wave_idx + 1 >= len(self.waves):
            return False
        self.wave_idx += 1
        wave = self.waves[self.wave_idx]
        for entry in wave["enemies"]:
            proto = self.enemy_defs[entry["type"]]
            for _ in range(entry.get("count", 1)):
                self.enemies.append(
                    Enemy(
                        uid=self._next_uid(),
                        type_id=entry["type"],
                        name=proto["name"],
                        hp=proto["hp"],
                        max_hp=proto["hp"],
                        speed=float(proto["speed"]),
                        dmg=proto["dmg"],
                        energy_drop=proto.get("energy", 0),
                        copper_drop=proto.get("copper", 0),
                    )
                )
        self._log(f"—— 第 {self.wave_idx + 1}/{len(self.waves)} 波敌人出现 ——")
        return True

    def _speed_of(self, e: Enemy) -> float:
        if e.freeze_turns > 0:
            return 0.0
        if e.slow_turns > 0:
            return e.speed * (1.0 - e.slow_value)
        return e.speed

    def _select(self, target: str) -> list[Enemy]:
        """目标选择：front(最前方)/all/strongest/weakest/random。"""
        if not self.enemies:
            return []
        if target == "all":
            return list(self.enemies)
        if target == "front":
            return [max(self.enemies, key=lambda e: e.pos)]
        if target == "strongest":
            return [max(self.enemies, key=lambda e: e.hp)]
        if target == "weakest":
            return [min(self.enemies, key=lambda e: e.hp)]
        return [self.rng.choice(self.enemies)]

    def _hit(self, enemy: Enemy, amount: int) -> None:
        if enemy.dead:
            return
        enemy.hp -= amount
        if enemy.hp <= 0:
            enemy.dead = True
            self.kills += 1
            gain = int(enemy.energy_drop * (1 + self.effects.energy_mult))
            self.energy = min(MAX_ENERGY, self.energy + gain)
            self.copper_pending += enemy.copper_drop
            self._log(
                f"【{enemy.name}】被消灭（元素 +{gain}，铜钱 +{enemy.copper_drop}）"
            )

    def _cleanup(self) -> None:
        self.enemies = [e for e in self.enemies if not e.dead]

    # ---------- 效果施加（符咒与天书共用） ----------

    def _apply_effect(self, effect: dict[str, Any], power: float = 1.0) -> None:
        etype = effect["type"]
        value = effect.get("value", 0)

        if etype == "damage":
            amount = int(value * (1 + self.effects.atk_mult) * power)
            targets = self._select(effect.get("target", "front"))
            for e in targets:
                self._hit(e, amount)
            if not targets:
                self._log("没有敌人可攻击")
        elif etype == "damage_all":
            amount = int(value * (1 + self.effects.atk_mult) * power)
            for e in list(self.enemies):
                self._hit(e, amount)
        elif etype == "slow":
            duration = int(effect.get("duration", 1))
            for e in self._select(effect.get("target", "front")):
                e.slow_turns = max(e.slow_turns, duration)
                e.slow_value = max(e.slow_value, value)
        elif etype == "freeze":
            duration = int(value)
            for e in self._select(effect.get("target", "all")):
                e.freeze_turns = max(e.freeze_turns, duration)
        elif etype == "heal":
            amount = int(value * power)
            healed = min(self.life_max, self.life + amount) - self.life
            self.life += healed
            self._log(f"恢复 {healed} 点生命（{self.life}/{self.life_max}）")
        elif etype == "draw":
            for _ in range(int(value)):
                self._draw_card()
        elif etype == "energy":
            self.energy = min(MAX_ENERGY, self.energy + int(value))
        elif etype == "copper_mult":
            self.battle_copper_mult += value
        else:
            raise ValueError(f"未知效果类型: {etype}")

        self._cleanup()

    # ---------- 玩家动作 ----------

    def play_talisman(self, index: int) -> tuple[bool, str]:
        """打出手牌中第 index 张符咒（0 基）。"""
        if self.status is not BattleStatus.RUNNING:
            return False, "战斗已结束"
        if not 0 <= index < len(self.hand.cards):
            return False, "手牌序号无效"
        card = self.hand.pop(index)
        self._log(f"你打出【{card.name}】")
        self._apply_effect(card.effect)
        self.deck.discard(card)
        return True, f"打出【{card.name}】"

    def cast_tianshu(self, skill_id: str) -> tuple[bool, str]:
        """发动已装备的天书技能（消耗元素能量）。"""
        if self.status is not BattleStatus.RUNNING:
            return False, "战斗已结束"
        skill = next((s for s in self.skill_defs if s["id"] == skill_id), None)
        if skill is None:
            return False, "未装备该天书技能"
        cost = skill["energy_cost"]
        if self.energy < cost:
            return False, f"元素能量不足（需 {cost}，当前 {self.energy}）"
        self.energy -= cost
        power = 1 + self.effects.skill_mult
        self._log(f"你发动天书【{skill['name']}】（消耗 {cost} 元素能量）")
        self._apply_effect(skill["effect"], power=power)
        return True, f"发动【{skill['name']}】"

    # ---------- 回合推进 ----------

    def end_round(self) -> BattleStatus:
        """结束玩家阶段：敌人推进/漏怪 -> 波次补充/胜负 -> 能量与抽牌。"""
        if self.status is not BattleStatus.RUNNING:
            return self.status
        self.round += 1
        if self.round > MAX_ROUNDS:
            self.status = BattleStatus.LOST
            self._log("力竭而败……")
            return self.status

        # 1) 敌人阶段：冰封 > 移动（减速生效）> 漏怪判定
        frozen = 0
        for e in list(self.enemies):
            if e.dead:
                continue
            if e.freeze_turns > 0:
                e.freeze_turns -= 1
                frozen += 1
                continue
            e.pos += self._speed_of(e)
            if e.slow_turns > 0:
                e.slow_turns -= 1
            if e.pos >= self.path_length:
                e.dead = True
                self.leaks += 1
                self.life -= e.dmg
                self._log(f"【{e.name}】突破防线！生命 -{e.dmg}")
        self._cleanup()
        if frozen:
            self._log(f"{frozen} 个敌人被冰封，无法移动")

        if self.life <= 0:
            self.life = 0
            self.status = BattleStatus.LOST
            self._log("你倒下了……战斗失败（可整装备战重试）")
            return self.status

        # 2) 波次补充 / 胜利判定
        if not self.enemies:
            if self.wave_idx + 1 < len(self.waves):
                self._spawn_next_wave()
            else:
                self.status = BattleStatus.WON
                self._log("所有敌人被肃清，战斗胜利！")
                return self.status

        # 3) 元素能量积攒 + 抽一张牌
        gain = int(ENERGY_PER_ROUND * (1 + self.effects.energy_mult))
        self.energy = min(MAX_ENERGY, self.energy + gain)
        burned_before = self._burned_total
        self._draw_card()
        if self._burned_total > burned_before:
            self._log(f"手牌已满，{self._burned_total - burned_before} 张符咒转入弃牌堆")
        return self.status

    # ---------- 自动策略（演示/测试用；手动游玩走 play_talisman/cast_tianshu） ----------

    def _card_score(self, card: TalismanCard) -> float:
        """ greedily 出牌评分（确定性，无随机）。"""
        eff = card.effect
        t = eff["type"]
        v = eff.get("value", 0)
        n = len(self.enemies)
        if t in ("damage", "damage_all"):
            if n == 0:
                return -1.0  # 无敌人时扣牌留用
            return 1000.0 + v * (n if t == "damage_all" else 1)
        if t == "freeze":
            return 800.0 + (500.0 if n >= 3 else 0.0)
        if t == "slow":
            return 700.0 + (300.0 if n >= 2 else 0.0)
        if t == "heal":
            return 600.0 if self.life < self.life_max * 0.5 else 0.0
        if t == "draw":
            return 500.0 if len(self.hand.cards) <= 2 else 50.0
        if t == "energy":
            return 400.0
        if t == "copper_mult":
            return 300.0
        return 0.0

    def auto_player_phase(self, play_all: bool = True) -> list[str]:
        """自动出牌阶段。play_all=False 时每回合只打一张最优伤害牌（演示用）。"""
        actions: list[str] = []
        if self.status is not BattleStatus.RUNNING:
            return actions
        if not play_all:
            best_idx, best_v = None, -1.0
            for i, c in enumerate(self.hand.cards):
                if c.effect["type"] in ("damage", "damage_all") and self.enemies:
                    v = c.effect.get("value", 0)
                    if v > best_v:
                        best_idx, best_v = i, v
            if best_idx is not None:
                ok, msg = self.play_talisman(best_idx)
                actions.append(msg)
            return actions
        while self.status is BattleStatus.RUNNING and self.hand.cards:
            idx = max(range(len(self.hand.cards)), key=lambda i: self._card_score(self.hand.cards[i]))
            if self._card_score(self.hand.cards[idx]) <= 0:
                break
            ok, msg = self.play_talisman(idx)
            if not ok:
                break
            actions.append(msg)
        return actions

    def auto_cast_tianshu(self) -> list[str]:
        """自动天书策略：低血先治疗 -> 多怪放大招 -> 群怪冻结 -> 其余按造价。"""
        actions: list[str] = []
        if self.status is not BattleStatus.RUNNING or not self.enemies:
            return actions
        candidates = [s for s in self.skill_defs if self.energy >= s["energy_cost"]]
        if not candidates:
            return actions
        if self.life < self.life_max * 0.9:  # 接近满血时不浪费治疗
            heals = [s for s in candidates if s["effect"]["type"] == "heal"]
            if heals:
                ok, msg = self.cast_tianshu(max(heals, key=lambda s: s["effect"]["value"])["id"])
                if ok:
                    actions.append(msg)
                    return actions
        damages = [s for s in candidates if s["effect"]["type"] == "damage_all"]
        if damages and len(self.enemies) >= 2:
            ok, msg = self.cast_tianshu(max(damages, key=lambda s: s["effect"]["value"])["id"])
            if ok:
                actions.append(msg)
                return actions
        freezes = [s for s in candidates if s["effect"]["type"] == "freeze"]
        if freezes and len(self.enemies) >= 3:
            ok, msg = self.cast_tianshu(freezes[0]["id"])
            if ok:
                actions.append(msg)
                return actions
        ok, msg = self.cast_tianshu(max(candidates, key=lambda s: s["energy_cost"])["id"])
        if ok:
            actions.append(msg)
        return actions

    # ---------- 展示 / 快照 ----------

    def enemy_lines(self) -> list[str]:
        """战场敌人一览（按推进位置降序 = 最前方在前）。"""
        ordered = sorted(self.enemies, key=lambda e: -e.pos)
        return [
            f"{e.name} HP {max(0, e.hp)}/{e.max_hp} 位置 {e.pos:.0f}/{self.path_length}"
            + (" [冻结]" if e.freeze_turns > 0 else "")
            + (f" [减速{e.slow_value:.0%}]" if e.slow_turns > 0 else "")
            for e in ordered
        ]

    def summary(self) -> dict[str, Any]:
        return {
            "status": self.status.value,
            "rounds": self.round,
            "wave": f"{self.wave_idx + 1}/{len(self.waves)}",
            "kills": self.kills,
            "leaks": self.leaks,
            "copper_pending": self.copper_pending,
            "life": self.life,
            "life_max": self.life_max,
            "energy": self.energy,
            "hand": self.hand.names(),
        }