"""鬼店测试：购买、铜钱校验、限购、效果生效。"""
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from game.config import GameConfig
from game.models import PlayerState, aggregate_effects
from game.shop import Shop


class ShopTest(unittest.TestCase):
    def setUp(self):
        self.cfg = GameConfig()
        self.player = PlayerState(copper=1000)
        self.shop = Shop(self.player, self.cfg)

    def test_stock_listing(self):
        stock = self.shop.stock()
        self.assertEqual([e["id"] for e in stock], self.cfg.shop_stock_ids)
        first = stock[0]
        item = self.cfg.item_defs[first["id"]]
        self.assertEqual(first["price"], item["price"])
        self.assertEqual(first["left"], item.get("limit", 1))
        self.assertEqual(first["bought"], 0)

    def test_buy_success(self):
        ok, msg = self.shop.buy("it_lingzhi")
        self.assertTrue(ok)
        self.assertEqual(self.player.copper, 1000 - 100)
        self.assertEqual(self.player.inventory["it_lingzhi"], 1)
        self.assertEqual(self.player.purchased["it_lingzhi"], 1)

    def test_buy_insufficient_copper(self):
        self.player.copper = 10
        ok, msg = self.shop.buy("it_lingzhi")
        self.assertFalse(ok)
        self.assertIn("铜钱不足", msg)
        self.assertEqual(self.player.copper, 10)
        self.assertEqual(self.player.inventory.get("it_lingzhi", 0), 0)

    def test_buy_limit_enforced(self):
        # it_hehuan 限购 1
        ok1, _ = self.shop.buy("it_hehuan")
        ok2, msg2 = self.shop.buy("it_hehuan")
        self.assertTrue(ok1)
        self.assertFalse(ok2)
        self.assertIn("限购", msg2)
        self.assertEqual(self.player.inventory["it_hehuan"], 1)
        self.assertEqual(self.player.copper, 1000 - 90)

    def test_limit_left_in_stock(self):
        self.shop.buy("it_hehuan")
        stock = {e["id"]: e for e in self.shop.stock()}
        self.assertEqual(stock["it_hehuan"]["left"], 0)
        self.assertEqual(stock["it_hehuan"]["bought"], 1)

    def test_buy_unknown_item(self):
        ok, msg = self.shop.buy("it_not_exist")
        self.assertFalse(ok)
        self.assertIn("不存在", msg)

    def test_buy_offstock_item(self):
        # it_polu 是掉落物品，不在鬼店库存
        ok, msg = self.shop.buy("it_polu")
        self.assertFalse(ok)
        self.assertIn("没有这件商品", msg)

    def test_effects_apply_to_player(self):
        """购买的天材地宝效果汇总后应改变玩家属性（生命上限等）。"""
        self.shop.buy("it_lingzhi")   # hp_add 25
        self.shop.buy("it_lingzhi")   # 再买一个 -> 50
        effects = aggregate_effects(self.player.inventory, self.cfg.item_defs)
        self.assertEqual(effects.hp_add, 50)
        self.assertEqual(self.player.base_life + effects.hp_add, 150)

    def test_all_shop_items_have_price_and_effects(self):
        for item_id in self.cfg.shop_stock_ids:
            item = self.cfg.item_defs[item_id]
            self.assertGreaterEqual(item["price"], 0)
            self.assertTrue(item.get("effects"), f"{item_id} 没有效果定义")
            self.assertTrue(item.get("shop"))


if __name__ == "__main__":
    unittest.main()