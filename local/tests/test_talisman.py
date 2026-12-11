"""符咒系统测试：品质权重抽取（可复现）、牌库/手牌管理、数据完整性。"""
import random
import sys
import unittest
from collections import Counter
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from game.config import GameConfig
from game.models import TalismanCard
from game.talisman import Deck, Hand, build_deck, draw_pool, weighted_choice

VALID_EFFECT_TYPES = {"damage", "damage_all", "slow", "freeze", "heal", "draw", "energy", "copper_mult"}


class WeightedDrawTest(unittest.TestCase):
    def setUp(self):
        self.cfg = GameConfig()
        self.weights = self.cfg.quality_weights

    def test_same_seed_same_sequence(self):
        """硬性要求：随机性可复现（注入 random.Random(seed)）。"""
        r1, r2 = random.Random(42), random.Random(42)
        seq1 = [weighted_choice(r1, self.weights) for _ in range(100)]
        seq2 = [weighted_choice(r2, self.weights) for _ in range(100)]
        self.assertEqual(seq1, seq2)
        # 同种子从头再来一遍（同一 rng 实例连续抽取），序列仍一致
        r3 = random.Random(42)
        self.assertEqual(
            [weighted_choice(r3, self.weights) for _ in range(10)],
            seq1[:10],
        )

    def test_different_seed_differs(self):
        r1, r2 = random.Random(1), random.Random(2)
        seq1 = [weighted_choice(r1, self.weights) for _ in range(50)]
        seq2 = [weighted_choice(r2, self.weights) for _ in range(50)]
        self.assertNotEqual(seq1, seq2)

    def test_distribution_matches_weights(self):
        rng = random.Random(2026)
        counts = Counter(weighted_choice(rng, self.weights) for _ in range(4000))
        total = sum(counts.values())
        # 期望比例 common 60% / rare 25% / epic 12% / legendary 3%（放宽到 ±5 个百分点）
        self.assertAlmostEqual(counts["common"] / total, 0.60, delta=0.05)
        self.assertAlmostEqual(counts["rare"] / total, 0.25, delta=0.05)
        self.assertAlmostEqual(counts["epic"] / total, 0.12, delta=0.05)
        self.assertAlmostEqual(counts["legendary"] / total, 0.03, delta=0.02)
        # 品质排序：凡品 > 灵品 > 仙品 > 神品
        self.assertGreater(counts["common"], counts["rare"])
        self.assertGreater(counts["rare"], counts["epic"])
        self.assertGreater(counts["epic"], counts["legendary"])

    def test_draw_pool_count_and_membership(self):
        rng = random.Random(5)
        drawn = draw_pool(rng, self.cfg.talismans, self.weights, 20)
        self.assertEqual(len(drawn), 20)
        valid_ids = {t["id"] for t in self.cfg.talismans}
        self.assertTrue(all(t["id"] in valid_ids for t in drawn))

    def test_build_deck_reproducible(self):
        d1 = build_deck(random.Random(9), self.cfg.talismans, self.weights, 14)
        d2 = build_deck(random.Random(9), self.cfg.talismans, self.weights, 14)
        self.assertEqual([c.talisman_id for c in d1], [c.talisman_id for c in d2])
        self.assertEqual(len(d1), 14)
        self.assertTrue(all(isinstance(c, TalismanCard) for c in d1))


class HandTest(unittest.TestCase):
    def _card(self, uid=0, name="火符"):
        return TalismanCard(uid=uid, talisman_id="t_fire1", name=name,
                            element="fire", quality="common",
                            effect={"type": "damage", "value": 1, "target": "front"})

    def test_limit_enforced(self):
        hand = Hand(limit=2)
        self.assertTrue(hand.add(self._card(0)))
        self.assertTrue(hand.add(self._card(1)))
        self.assertFalse(hand.add(self._card(2)))  # 已满
        self.assertEqual(len(hand), 2)

    def test_pop_returns_card(self):
        hand = Hand(limit=3)
        hand.add(self._card(0, "A"))
        hand.add(self._card(1, "B"))
        card = hand.pop(0)
        self.assertEqual(card.name, "A")
        self.assertEqual(hand.names(), ["B"])

    def test_invalid_limit(self):
        with self.assertRaises(ValueError):
            Hand(limit=0)


class DeckTest(unittest.TestCase):
    def _cards(self, n):
        return [self._card(i) for i in range(n)]

    def _card(self, uid):
        return TalismanCard(uid=uid, talisman_id="t_fire1", name=f"符{uid}",
                            element="fire", quality="common",
                            effect={"type": "damage", "value": 1, "target": "front"})

    def test_draw_and_exhaust(self):
        deck = Deck(self._cards(3))
        self.assertEqual(len(deck), 3)
        self.assertIsNotNone(deck.draw())
        self.assertIsNotNone(deck.draw())
        self.assertIsNotNone(deck.draw())
        self.assertIsNone(deck.draw())  # 抽空

    def test_reshuffle_recycles_discards(self):
        rng = random.Random(3)
        deck = Deck(self._cards(2))
        c1 = deck.draw(rng)
        c2 = deck.draw(rng)
        self.assertIsNone(deck.draw(rng))   # 两堆皆空 -> 无牌可抽
        deck.discard(c1)
        deck.discard(c2)
        self.assertIsNotNone(deck.draw(rng))   # 弃牌堆回收
        self.assertIsNotNone(deck.draw(rng))
        self.assertIsNone(deck.draw(rng))

    def test_len_counts_both_piles(self):
        deck = Deck(self._cards(3))
        c = deck.draw()
        deck.discard(c)
        self.assertEqual(len(deck), 3)


class DataIntegrityTest(unittest.TestCase):
    """数据文件完整性：所有测试与运行时都依赖这些约束。"""

    def setUp(self):
        self.cfg = GameConfig()

    def test_talisman_ids_unique(self):
        ids = [t["id"] for t in self.cfg.talismans]
        self.assertEqual(len(ids), len(set(ids)))

    def test_talisman_quality_valid(self):
        for t in self.cfg.talismans:
            self.assertIn(t["quality"], self.cfg.quality_weights, t["id"])

    def test_talisman_effect_types_valid(self):
        for t in self.cfg.talismans:
            self.assertIn(t["effect"]["type"], VALID_EFFECT_TYPES, t["id"])

    def test_tianshu_ids_unique(self):
        ids = [s["id"] for s in self.cfg.tianshu_skills]
        self.assertEqual(len(ids), len(set(ids)))

    def test_tianshu_effect_types_valid(self):
        for s in self.cfg.tianshu_skills:
            self.assertIn(s["effect"]["type"], VALID_EFFECT_TYPES, s["id"])
            self.assertGreaterEqual(s["energy_cost"], 0)

    def test_item_ids_unique_and_shop_refs_exist(self):
        items = self.cfg.item_defs
        self.assertGreater(len(items), 0)
        for item_id in self.cfg.shop_stock_ids:
            self.assertIn(item_id, items, f"鬼店库存引用了不存在的物品 {item_id}")

    def test_level_refs_valid(self):
        enemy_ids = set(self.cfg.enemy_defs)
        item_ids = set(self.cfg.item_defs)
        level_ids = {lv["id"] for lv in self.cfg.levels}
        self.assertEqual(len(level_ids), len(self.cfg.levels))
        for lv in self.cfg.levels:
            prev = lv.get("unlock_after")
            self.assertTrue(prev is None or prev in level_ids, lv["id"])
            for wave in lv["waves"]:
                for entry in wave["enemies"]:
                    self.assertIn(entry["type"], enemy_ids, lv["id"])
            for drop in lv.get("drops", []):
                self.assertIn(drop["item"], item_ids, lv["id"])


if __name__ == "__main__":
    unittest.main()