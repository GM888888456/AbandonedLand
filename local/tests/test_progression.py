"""关卡推进测试：解锁门槛、胜利结算、升级、天书解锁、掉落、跨存档连续性。"""
import random
import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from game.battle import Battle
from game.config import GameConfig
from game.level import (
    is_unlocked,
    newly_unlocked_levels,
    on_defeat,
    on_victory,
    unlocked_levels,
)
from game.models import PlayerState, aggregate_effects
from game.save import SaveManager
from game.tianshu import (
    MAX_EQUIPPED,
    check_unlocks,
    equip,
    equip_best_available,
    unequip,
    unlock_condition_met,
)


def win_level(player, cfg, level_id, seed=1, copper_pending=100):
    """构造一场必胜战斗并走 on_victory 结算（不依赖真实战斗平衡）。"""
    level_def = cfg.level_by_id(level_id)
    b = Battle(
        level_def=level_def,
        enemy_defs=cfg.enemy_defs,
        player=player,
        effects=aggregate_effects(player.inventory, cfg.item_defs),
        talisman_defs=cfg.talismans,
        quality_weights=cfg.quality_weights,
        skill_defs=[],
        rng=random.Random(seed),
        path_length=cfg.path_length,
    )
    b.copper_pending = copper_pending
    return on_victory(player, level_def, b, cfg)


class UnlockTest(unittest.TestCase):
    def setUp(self):
        self.cfg = GameConfig()
        self.player = PlayerState()

    def test_level1_unlocked_others_locked(self):
        self.assertTrue(is_unlocked(self.cfg.level_by_id(1), self.player))
        for level_id in (2, 3, 4, 5):
            self.assertFalse(
                is_unlocked(self.cfg.level_by_id(level_id), self.player),
                f"关卡 {level_id} 不应在开局解锁",
            )

    def test_clearing_level_unlocks_next(self):
        report = win_level(self.player, self.cfg, 1)
        self.assertIn(1, self.player.levels_cleared)   # 关卡 1 已通关
        self.assertTrue(is_unlocked(self.cfg.level_by_id(2), self.player))  # 关卡 2 解锁
        self.assertIn(2, report["unlocked_next"])
        self.assertEqual(len(unlocked_levels(self.cfg, self.player)), 2)

    def test_newly_unlocked_levels(self):
        win_level(self.player, self.cfg, 1)
        self.assertEqual(newly_unlocked_levels(self.cfg, self.player, 1), [2])


class VictorySettlementTest(unittest.TestCase):
    def setUp(self):
        self.cfg = GameConfig()
        self.player = PlayerState()

    def test_first_clear_rewards(self):
        report = win_level(self.player, self.cfg, 1, copper_pending=100)
        # 铜钱 = 击杀 100 * (1+0) * (1+0) + 关卡奖励 60
        self.assertEqual(report["copper"], 160)
        self.assertEqual(self.player.copper, 120 + 160)
        self.assertTrue(report["first_clear"])
        self.assertEqual(report["xp"], 40)
        self.assertEqual(self.player.xp, 40)

    def test_replay_not_first_clear(self):
        win_level(self.player, self.cfg, 1)
        copper_before = self.player.copper
        report = win_level(self.player, self.cfg, 1)
        self.assertFalse(report["first_clear"])
        self.assertEqual(report["copper"], 160)  # 重玩仍有基础奖励（可刷钱）
        self.assertGreater(self.player.copper, copper_before)

    def test_copper_mult_from_items(self):
        self.player.inventory["it_tongqian"] = 1  # 铜钱 +20%
        report = win_level(self.player, self.cfg, 1, copper_pending=100)
        # 100 * 1.2 + 60 = 180
        self.assertEqual(report["copper"], 180)

    def test_level_up_grants_life(self):
        # 关卡 1 经验 40；连打 3 次 = 120 经验 -> Lv.2（需 100）
        win_level(self.player, self.cfg, 1)
        win_level(self.player, self.cfg, 1)
        report = win_level(self.player, self.cfg, 1)
        self.assertEqual(self.player.level, 2)
        self.assertEqual(self.player.base_life, 110)
        self.assertIn(2, report["level_ups"])
        self.assertEqual(self.player.xp, 20)  # 120 - 100

    def test_defeat_consolation_only(self):
        from game.battle import CONSOLATION_RATE

        b = Battle(
            level_def=self.cfg.level_by_id(1),
            enemy_defs=self.cfg.enemy_defs,
            player=self.player,
            effects=aggregate_effects({}, self.cfg.item_defs),
            talisman_defs=self.cfg.talismans,
            quality_weights=self.cfg.quality_weights,
            skill_defs=[],
            rng=random.Random(1),
        )
        b.copper_pending = 100
        copper_before = self.player.copper
        report = on_defeat(self.player, b, self.cfg)
        self.assertEqual(report["consolation"], int(100 * CONSOLATION_RATE))
        self.assertEqual(self.player.copper, copper_before + int(100 * CONSOLATION_RATE))
        self.assertEqual(self.player.levels_cleared, [])  # 失败不推进


class TianshuProgressionTest(unittest.TestCase):
    def setUp(self):
        self.cfg = GameConfig()
        self.player = PlayerState()
        self.player.unlocked_tianshu = ["sk_thunder"]
        self.player.equipped_tianshu = ["sk_thunder"]

    def test_unlock_conditions(self):
        self.assertTrue(unlock_condition_met(None, self.player))
        self.assertFalse(unlock_condition_met({"type": "player_level", "value": 2}, self.player))
        self.player.level = 2
        self.assertTrue(unlock_condition_met({"type": "player_level", "value": 2}, self.player))
        self.assertFalse(
            unlock_condition_met({"type": "levels_cleared", "value": 3}, self.player)
        )
        self.player.levels_cleared = [1, 2, 3]
        self.assertTrue(
            unlock_condition_met({"type": "levels_cleared", "value": 3}, self.player)
        )

    def test_level_up_unlocks_tianshu(self):
        self.player.level = 2  # sk_ice 条件：玩家等级 2
        newly = check_unlocks(self.player, self.cfg.tianshu_skills)
        self.assertIn("sk_ice", newly)
        self.assertIn("sk_ice", self.player.unlocked_tianshu)
        # 自动补进装备栏
        self.assertIn("sk_ice", self.player.equipped_tianshu)

    def test_cleared_count_unlocks_tianshu(self):
        self.player.levels_cleared = [1, 2, 3]  # sk_heal 条件：通关 3 关
        newly = check_unlocks(self.player, self.cfg.tianshu_skills)
        self.assertIn("sk_heal", newly)

    def test_equip_limits(self):
        for sid in ("sk_ice", "sk_heal", "sk_wind", "sk_storm"):
            self.player.unlocked_tianshu.append(sid)
        # 初始已装备 sk_thunder，剩 2 个空位
        ok1, _ = equip(self.player, "sk_ice", self.cfg.tianshu_skills)
        ok2, _ = equip(self.player, "sk_heal", self.cfg.tianshu_skills)
        ok3, msg3 = equip(self.player, "sk_wind", self.cfg.tianshu_skills)
        self.assertTrue(ok1 and ok2)
        self.assertFalse(ok3)          # 第 3 个应因满栏失败
        self.assertIn("已满", msg3)
        self.assertEqual(len(self.player.equipped_tianshu), MAX_EQUIPPED)
        ok, _ = unequip(self.player, "sk_ice")
        self.assertTrue(ok)
        ok, _ = equip(self.player, "sk_wind", self.cfg.tianshu_skills)
        self.assertTrue(ok)

    def test_equip_best_available_keeps_manual_choice(self):
        self.player.unlocked_tianshu = ["sk_thunder", "sk_ice", "sk_heal"]
        self.player.equipped_tianshu = ["sk_heal"]  # 手动只留回春
        equip_best_available(self.player, self.cfg.tianshu_skills)
        # 补位时保留已有选择，按技能表顺序补五雷、冰棺
        self.assertEqual(self.player.equipped_tianshu, ["sk_heal", "sk_thunder", "sk_ice"])


class DropTest(unittest.TestCase):
    def setUp(self):
        self.cfg = GameConfig()
        self.player = PlayerState()

    def test_drops_collected_with_forced_rng(self):
        """强制 rng.random()=0.0 -> 关卡 2 的 60% 掉落必得。"""
        level_def = self.cfg.level_by_id(2)
        b = Battle(
            level_def=level_def,
            enemy_defs=self.cfg.enemy_defs,
            player=self.player,
            effects=aggregate_effects({}, self.cfg.item_defs),
            talisman_defs=self.cfg.talismans,
            quality_weights=self.cfg.quality_weights,
            skill_defs=[],
            rng=random.Random(1),
        )

        class ForcedRng:
            def random(self):
                return 0.0

        b.rng = ForcedRng()
        report = on_victory(self.player, level_def, b, self.cfg)
        self.assertIn("it_polu", report["drops"])
        self.assertEqual(self.player.inventory["it_polu"], 1)

    def test_drops_not_collected_with_high_rng(self):
        level_def = self.cfg.level_by_id(2)
        b = Battle(
            level_def=level_def,
            enemy_defs=self.cfg.enemy_defs,
            player=self.player,
            effects=aggregate_effects({}, self.cfg.item_defs),
            talisman_defs=self.cfg.talismans,
            quality_weights=self.cfg.quality_weights,
            skill_defs=[],
            rng=random.Random(1),
        )

        class NeverRng:
            def random(self):
                return 0.999

        b.rng = NeverRng()
        report = on_victory(self.player, level_def, b, self.cfg)
        self.assertEqual(report["drops"], [])


class SaveContinuityTest(unittest.TestCase):
    """推进 + 存档 + 读档的端到端连续性。"""

    def test_progress_survives_restart(self):
        with tempfile.TemporaryDirectory() as tmp:
            sm = SaveManager(tmp)
            cfg = GameConfig()
            player = sm.new_game(slot="prog")
            win_level(player, cfg, 1)
            sm.save(player, "prog")

            # 模拟重启：新实例读档，进度还在，且可继续推进
            sm2 = SaveManager(tmp)
            player2 = sm2.load("prog")
            self.assertEqual(player2.levels_cleared, [1])
            self.assertTrue(is_unlocked(cfg.level_by_id(2), player2))
            win_level(player2, cfg, 2)
            self.assertEqual(sorted(player2.levels_cleared), [1, 2])
            sm2.save(player2, "prog")

            player3 = SaveManager(tmp).load("prog")
            self.assertEqual(sorted(player3.levels_cleared), [1, 2])


if __name__ == "__main__":
    unittest.main()