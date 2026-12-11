"""战斗系统测试：波次、推进、漏怪、符咒/天书效果、胜负、能量、确定性。"""
import random
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from game.battle import (
    BASE_HAND_SIZE,
    ENERGY_PER_ROUND,
    Battle,
    BattleStatus,
)
from game.config import GameConfig
from game.models import ItemEffects, PlayerState


def make_battle(level_id=1, seed=1, effects=None, skill_ids=("sk_thunder",),
                path_length=None):
    cfg = GameConfig()
    player = PlayerState()
    effects = effects if effects is not None else ItemEffects()
    skills = [cfg.tianshu_by_id[sid] for sid in skill_ids]
    return Battle(
        level_def=cfg.level_by_id(level_id),
        enemy_defs=cfg.enemy_defs,
        player=player,
        effects=effects,
        talisman_defs=cfg.talismans,
        quality_weights=cfg.quality_weights,
        skill_defs=skills,
        rng=random.Random(seed),
        path_length=path_length or cfg.path_length,
    )


class BattleInitTest(unittest.TestCase):
    def test_initial_state(self):
        b = make_battle(seed=1)
        self.assertIs(b.status, BattleStatus.RUNNING)
        self.assertEqual(b.life, b.life_max)          # 100
        self.assertEqual(len(b.hand.cards), BASE_HAND_SIZE)
        self.assertEqual(b.wave_idx, 0)               # 第 1 波已生成
        self.assertEqual(len(b.enemies), 5)           # 关卡 1 第 1 波：5 游魂
        self.assertEqual(b.energy, 0)
        self.assertEqual(b.round, 0)

    def test_hp_add_from_items_raises_life(self):
        b = make_battle(effects=ItemEffects(hp_add=30))
        self.assertEqual(b.life_max, 130)
        self.assertEqual(b.life, 130)

    def test_hand_add_from_items(self):
        b = make_battle(effects=ItemEffects(hand_add=2))
        self.assertEqual(len(b.hand.cards), BASE_HAND_SIZE + 2)


class EnemyMovementTest(unittest.TestCase):
    def test_enemies_advance_each_round(self):
        b = make_battle(seed=1)
        e = b.enemies[0]
        before = e.pos
        b.end_round()
        self.assertGreater(e.pos, before)

    def test_freeze_stops_movement(self):
        b = make_battle(seed=1)
        e = b.enemies[0]
        e.freeze_turns = 1
        before = e.pos
        b.end_round()
        self.assertEqual(e.pos, before)       # 冻结回合不移动
        self.assertEqual(e.freeze_turns, 0)   # 冻结层数消耗

    def test_slow_reduces_speed(self):
        b = make_battle(seed=1)
        e = b.enemies[0]                      # 游魂 speed=2
        e.slow_turns = 2
        e.slow_value = 0.5
        before = e.pos
        b.end_round()
        self.assertAlmostEqual(e.pos - before, 1.0)  # 2 * (1-0.5) = 1

    def test_leak_damages_life_and_removes_enemy(self):
        b = make_battle(seed=1)
        e = b.enemies[0]
        e.pos = b.path_length - 1             # 下回合必漏
        e.speed = 2
        life_before = b.life
        b.end_round()
        self.assertEqual(b.life, life_before - e.dmg)
        self.assertEqual(b.leaks, 1)
        self.assertNotIn(e, b.enemies)

    def test_defeat_when_life_reaches_zero(self):
        """不出牌硬抗：漏怪扣光生命 -> 战败。"""
        b = make_battle(level_id=1, seed=3)
        guard = 0
        while b.status is BattleStatus.RUNNING and guard < 200:
            b.end_round()
            guard += 1
        self.assertIs(b.status, BattleStatus.LOST)
        self.assertEqual(b.life, 0)


class TalismanEffectTest(unittest.TestCase):
    def test_damage_kills_and_grants_rewards(self):
        b = make_battle(seed=1)
        front = max(b.enemies, key=lambda e: e.pos)
        energy_before = b.energy
        copper_before = b.copper_pending
        b._apply_effect({"type": "damage", "value": 999, "target": "front"})
        self.assertNotIn(front, b.enemies)
        self.assertEqual(b.kills, 1)
        self.assertGreater(b.energy, energy_before)          # 击杀给能量
        self.assertGreater(b.copper_pending, copper_before)  # 击杀记铜钱

    def test_atk_mult_scales_damage(self):
        b_no = make_battle(seed=1)
        b_yes = make_battle(seed=1, effects=ItemEffects(atk_mult=0.5))
        b_no._apply_effect({"type": "damage", "value": 20, "target": "front"})
        b_yes._apply_effect({"type": "damage", "value": 20, "target": "front"})
        # 游魂 40 HP：20 伤打不死，30 伤（+50%）也打不死，但血量不同
        e_no = max(b_no.enemies, key=lambda e: e.pos)
        e_yes = max(b_yes.enemies, key=lambda e: e.pos)
        self.assertEqual(e_no.hp, 20)
        self.assertEqual(e_yes.hp, 10)

    def test_damage_all_hits_everyone(self):
        b = make_battle(seed=1)
        n = len(b.enemies)
        b._apply_effect({"type": "damage_all", "value": 999})
        self.assertEqual(b.kills, n)
        self.assertEqual(b.enemies, [])

    def test_play_talisman_via_hand(self):
        b = make_battle(seed=1)
        hand_before = len(b.hand.cards)
        ok, msg = b.play_talisman(0)
        self.assertTrue(ok)
        self.assertEqual(len(b.hand.cards), hand_before - 1)
        self.assertEqual(len(b.deck.discard_pile), 1)  # 打出后进弃牌堆

    def test_play_invalid_index(self):
        b = make_battle(seed=1)
        ok, msg = b.play_talisman(99)
        self.assertFalse(ok)

    def test_heal_capped_at_life_max(self):
        b = make_battle(seed=1)
        b.life = 50
        b._apply_effect({"type": "heal", "value": 999})
        self.assertEqual(b.life, b.life_max)

    def test_freeze_effect_applies(self):
        b = make_battle(seed=1)
        b._apply_effect({"type": "freeze", "value": 2, "target": "all"})
        self.assertTrue(all(e.freeze_turns == 2 for e in b.enemies))


class TianshuCastTest(unittest.TestCase):
    def test_cast_requires_energy(self):
        b = make_battle(seed=1, skill_ids=("sk_thunder",))  # 造价 40
        ok, msg = b.cast_tianshu("sk_thunder")
        self.assertFalse(ok)
        self.assertIn("不足", msg)

    def test_cast_success_drains_energy(self):
        from game.models import Enemy

        b = make_battle(seed=1, skill_ids=("sk_thunder",))  # 造价 40
        b.energy = 100
        # 用一个打不死、无能量掉落的靶子，隔离出纯粹的能量消耗
        dummy = Enemy(uid=999, type_id="huapi", name="画皮", hp=500, max_hp=500,
                      speed=1, dmg=1, energy_drop=0, copper_drop=0)
        b.enemies = [dummy]
        ok, msg = b.cast_tianshu("sk_thunder")
        self.assertTrue(ok)
        self.assertEqual(b.energy, 60)            # 100 - 40
        self.assertEqual(dummy.hp, 500 - 45)      # 45 点群体伤害

    def test_cast_kill_rewards_add_energy(self):
        # 反面验证：击杀会返还能量（五雷 45 伤全灭 5 游魂，每个 +8 能量）
        b = make_battle(seed=1, skill_ids=("sk_thunder",))
        b.energy = 100
        b.cast_tianshu("sk_thunder")
        self.assertEqual(b.kills, 5)
        self.assertEqual(b.energy, 100 - 40 + 5 * 8)

    def test_cast_unequipped_skill_rejected(self):
        b = make_battle(seed=1, skill_ids=("sk_thunder",))
        b.energy = 200
        ok, msg = b.cast_tianshu("sk_ice")  # 未装备
        self.assertFalse(ok)

    def test_skill_mult_scales_tianshu(self):
        # 五雷正法基础 45 伤；skill_mult +50% -> 67 伤。
        # 对 100 HP 的画皮：无加成剩 55，有加成剩 33。
        from game.models import Enemy

        def hp_left(mult):
            b = make_battle(seed=1, effects=ItemEffects(skill_mult=mult))
            b.energy = 100
            dummy = Enemy(uid=999, type_id="huapi", name="画皮", hp=100,
                          max_hp=100, speed=1, dmg=1, energy_drop=0, copper_drop=0)
            b.enemies = [dummy]
            ok, _ = b.cast_tianshu("sk_thunder")
            self.assertTrue(ok)
            return dummy.hp

        self.assertEqual(hp_left(0.0), 55)
        self.assertEqual(hp_left(0.5), 33)


class WaveAndRoundTest(unittest.TestCase):
    def test_next_wave_spawns_after_clear(self):
        b = make_battle(level_id=1, seed=1)
        self.assertEqual(b.wave_idx, 0)
        b._apply_effect({"type": "damage_all", "value": 999})  # 清空第 1 波
        b.end_round()
        self.assertEqual(b.wave_idx, 1)                        # 第 2 波出现
        self.assertEqual(len(b.enemies), 5)                    # 4 游魂 + 1 纸人
        self.assertIs(b.status, BattleStatus.RUNNING)

    def test_energy_gains_each_round(self):
        b = make_battle(seed=1)
        before = b.energy
        b.end_round()
        # 无击杀时：每回合基础能量（击杀奖励可能混入，这里用空场关卡验证较难，
        # 改为直接检查能量增量 >= 基础值）
        self.assertGreaterEqual(b.energy - before, ENERGY_PER_ROUND)

    def test_energy_mult_scales_round_gain(self):
        b0 = make_battle(seed=1)
        b1 = make_battle(seed=1, effects=ItemEffects(energy_mult=1.0))
        b0.end_round()
        b1.end_round()
        self.assertGreater(b1.energy, b0.energy)

    def test_victory_with_full_auto_strategy(self):
        """完整自动策略（出牌+天书）应能打赢关卡 1。"""
        b = make_battle(level_id=1, seed=11)
        guard = 0
        while b.status is BattleStatus.RUNNING and guard < 200:
            b.auto_cast_tianshu()
            b.auto_player_phase(play_all=True)
            b.end_round()
            guard += 1
        self.assertIs(b.status, BattleStatus.WON, f"战斗日志: {b.log[-5:]}")
        self.assertGreater(b.kills, 0)
        self.assertGreater(b.copper_pending, 0)

    def test_deterministic_same_seed_same_result(self):
        def run(seed):
            b = make_battle(level_id=1, seed=seed)
            guard = 0
            while b.status is BattleStatus.RUNNING and guard < 200:
                b.auto_cast_tianshu()
                b.auto_player_phase(play_all=True)
                b.end_round()
                guard += 1
            return b.summary()

        self.assertEqual(run(77), run(77))

    def test_different_seed_may_differ_but_runs(self):
        b = make_battle(level_id=1, seed=123)
        guard = 0
        while b.status is BattleStatus.RUNNING and guard < 200:
            b.auto_cast_tianshu()
            b.auto_player_phase(play_all=True)
            b.end_round()
            guard += 1
        self.assertIn(b.status, (BattleStatus.WON, BattleStatus.LOST))

    def test_action_after_battle_end_rejected(self):
        b = make_battle(level_id=1, seed=3)
        guard = 0
        while b.status is BattleStatus.RUNNING and guard < 200:
            b.end_round()
            guard += 1
        self.assertIs(b.status, BattleStatus.LOST)
        ok, msg = b.play_talisman(0)
        self.assertFalse(ok)
        self.assertEqual(msg, "战斗已结束")


if __name__ == "__main__":
    unittest.main()