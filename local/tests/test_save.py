"""存档系统测试：新游戏/保存/读取/版本号/损坏处理/原子性。"""
import json
import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from game.models import SAVE_VERSION, PlayerState
from game.save import DEFAULT_SLOT, SaveError, SaveManager


class SaveManagerTest(unittest.TestCase):
    def setUp(self):
        self._tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self._tmp.cleanup)
        self.dir = Path(self._tmp.name)
        self.sm = SaveManager(self.dir)

    # ---------- 基本闭环 ----------

    def test_new_game_creates_file_with_version(self):
        player = self.sm.new_game(name="测试客", slot="t1", starter_tianshu=["sk_thunder"])
        path = self.sm.path_for("t1")
        self.assertTrue(path.exists())
        data = json.loads(path.read_text(encoding="utf-8"))
        self.assertEqual(data["version"], SAVE_VERSION)
        self.assertIn("saved_at", data)
        self.assertEqual(data["player"]["name"], "测试客")
        self.assertEqual(data["player"]["unlocked_tianshu"], ["sk_thunder"])
        self.assertEqual(player.name, "测试客")

    def test_roundtrip_preserves_all_fields(self):
        player = self.sm.new_game(name="阿飘", slot="t2")
        player.copper = 999
        player.level = 3
        player.xp = 55
        player.levels_cleared = [1, 2]
        player.inventory = {"it_lingzhi": 2, "it_polu": 1}
        player.purchased = {"it_lingzhi": 2}
        player.equipped_tianshu = ["sk_thunder", "sk_ice"]
        player.total_kills = 42
        self.sm.save(player, "t2")

        loaded = self.sm.load("t2")
        self.assertEqual(loaded.to_dict(), player.to_dict())

    def test_overwrite_keeps_latest(self):
        player = self.sm.new_game(slot="t3")
        player.copper = 111
        self.sm.save(player, "t3")
        player.copper = 222
        self.sm.save(player, "t3")
        self.assertEqual(self.sm.load("t3").copper, 222)

    def test_simulate_restart_data_not_lost(self):
        """模拟关闭重开：全新 SaveManager 实例读档，数据不丢。"""
        player = self.sm.new_game(name="旧档", slot="t4")
        player.copper = 777
        player.levels_cleared = [1]
        self.sm.save(player, "t4")

        new_sm = SaveManager(self.dir)  # 全新实例，模拟进程重启
        loaded = new_sm.load("t4")
        self.assertEqual(loaded.name, "旧档")
        self.assertEqual(loaded.copper, 777)
        self.assertEqual(loaded.levels_cleared, [1])

    # ---------- 异常路径 ----------

    def test_load_missing_slot_raises(self):
        with self.assertRaises(SaveError):
            self.sm.load("no_such_slot")

    def test_corrupt_json_raises(self):
        self.sm.new_game(slot="bad")
        self.sm.path_for("bad").write_text("{ not valid json !!", encoding="utf-8")
        with self.assertRaises(SaveError):
            self.sm.load("bad")

    def test_missing_version_field_raises(self):
        self.dir.mkdir(parents=True, exist_ok=True)
        path = self.sm.path_for("noversion")
        path.write_text(json.dumps({"player": PlayerState().to_dict()}), encoding="utf-8")
        with self.assertRaises(SaveError):
            self.sm.load("noversion")

    def test_future_version_raises(self):
        """版本号高于程序支持的版本 -> 拒绝读取（防止旧程序读新档损坏数据）。"""
        self.sm.new_game(slot="future")
        path = self.sm.path_for("future")
        data = json.loads(path.read_text(encoding="utf-8"))
        data["version"] = SAVE_VERSION + 99
        path.write_text(json.dumps(data), encoding="utf-8")
        with self.assertRaises(SaveError):
            self.sm.load("future")

    def test_missing_player_key_raises(self):
        self.dir.mkdir(parents=True, exist_ok=True)
        self.sm.path_for("empty").write_text(json.dumps({"version": 1}), encoding="utf-8")
        with self.assertRaises(SaveError):
            self.sm.load("empty")

    def test_invalid_slot_name_rejected(self):
        with self.assertRaises(SaveError):
            self.sm.path_for("../evil")

    # ---------- 行为细节 ----------

    def test_save_is_atomic_no_tmp_leftovers(self):
        self.sm.new_game(slot="atomic")
        leftovers = [p for p in self.dir.iterdir() if p.suffix == ".tmp"]
        self.assertEqual(leftovers, [])

    def test_delete(self):
        self.sm.new_game(slot="del")
        self.assertTrue(self.sm.exists("del"))
        self.assertTrue(self.sm.delete("del"))
        self.assertFalse(self.sm.exists("del"))
        self.assertFalse(self.sm.delete("del"))  # 再删返回 False

    def test_list_slots(self):
        self.sm.new_game(slot="a")
        self.sm.new_game(slot="b")
        self.assertEqual(self.sm.list_slots(), ["a", "b"])

    def test_from_dict_ignores_unknown_fields(self):
        """前向兼容：存档里多出来的字段不应导致读取失败。"""
        data = PlayerState().to_dict()
        data["future_field"] = 123
        p = PlayerState.from_dict(data)
        self.assertEqual(p.name, "无名旅人")

    def test_default_slot_path(self):
        self.assertEqual(self.sm.path_for().name, f"{DEFAULT_SLOT}.json")


if __name__ == "__main__":
    unittest.main()