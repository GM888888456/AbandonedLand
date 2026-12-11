#!/usr/bin/env python3
"""《遗弃之地》(AbandonedLand) 本地版 —— 命令行入口。

用法：
    python3 run.py                 # 脚本化演示完整闭环：
                                   #   新游戏 → 关卡战斗(胜/败重试) → 鬼店购物
                                   #   → 存档 → 模拟重开读档 → 继续推进
    python3 run.py --interactive   # 手动可玩：菜单 + 回合制战斗指令
    python3 run.py --seed 42       # 指定随机种子（复现同一局）
    python3 run.py --slot demo     # 使用非默认存档槽位

仅标准库，完全离线，无网络请求。
"""
from __future__ import annotations

import argparse
import random
import sys
from pathlib import Path

# 保证从任意目录 `python3 .../run.py` 都能 import game 包
sys.path.insert(0, str(Path(__file__).resolve().parent))

from game import __version__
from game.battle import Battle, BattleStatus
from game.config import GameConfig
from game.level import (
    is_unlocked,
    on_defeat,
    on_victory,
    unlocked_levels,
)
from game.models import SAVE_VERSION, PlayerState, aggregate_effects
from game.save import SaveError, SaveManager
from game.shop import Shop
from game.tianshu import equipped_skill_defs

LINE = "=" * 62
THIN = "-" * 62


def banner(text: str) -> None:
    print(f"\n{LINE}\n  {text}\n{LINE}")


def step(text: str) -> None:
    print(f"\n## {text}")


# ---------------------------------------------------------------- 玩家状态展示

def show_player(player: PlayerState, cfg: GameConfig) -> None:
    effects = aggregate_effects(player.inventory, cfg.item_defs)
    life_max = player.base_life + effects.hp_add
    print(f"玩家：{player.name}  等级 Lv.{player.level}  经验 {player.xp}")
    print(f"铜钱：{player.copper}  生命上限：{life_max}（基础 {player.base_life}"
          f" + 天材地宝 {effects.hp_add}）")
    print(f"已通关：{player.levels_cleared or '无'}  总击杀：{player.total_kills}"
          f"  总战斗：{player.total_battles}")
    eff_parts = []
    if effects.atk_mult:
        eff_parts.append(f"符咒伤害 +{effects.atk_mult:.0%}")
    if effects.energy_mult:
        eff_parts.append(f"能量获取 +{effects.energy_mult:.0%}")
    if effects.copper_mult:
        eff_parts.append(f"铜钱获取 +{effects.copper_mult:.0%}")
    if effects.hand_add:
        eff_parts.append(f"手牌上限 +{effects.hand_add}")
    if effects.skill_mult:
        eff_parts.append(f"天书威力 +{effects.skill_mult:.0%}")
    print("天材地宝加成：" + ("、".join(eff_parts) if eff_parts else "无"))
    inv = {k: v for k, v in player.inventory.items() if v > 0}
    if inv:
        names = "、".join(
            f"{cfg.item_defs[i]['name']}x{c}" if i in cfg.item_defs else f"{i}x{c}"
            for i, c in sorted(inv.items())
        )
        print(f"背包（阴阳两界收集）：{names}")
    else:
        print("背包（阴阳两界收集）：空")
    if player.unlocked_tianshu:
        eq = "、".join(player.equipped_tianshu) or "无"
        print(f"天书解锁：{'、'.join(player.unlocked_tianshu)}（装备：{eq}）")
    else:
        print("天书解锁：无")


# ---------------------------------------------------------------- 战斗驱动

def run_auto_battle(
    battle: Battle,
    play_all: bool = True,
    cast_tianshu: bool = True,
) -> Battle:
    """用自动策略把一场战斗打到底（演示用；手动见 --interactive）。"""
    seen = 0
    while battle.status is BattleStatus.RUNNING:
        if cast_tianshu:
            battle.auto_cast_tianshu()  # 日志统一在下方按回合打印
        battle.auto_player_phase(play_all=play_all)
        # 打印本回合新增日志
        for line in battle.log[seen:]:
            print(f"    {line}")
        seen = len(battle.log)
        battle.end_round()
        for line in battle.log[seen:]:
            print(f"    {line}")
        seen = len(battle.log)
    for line in battle.log[seen:]:
        print(f"    {line}")
    return battle


def make_battle(
    cfg: GameConfig, player: PlayerState, level_def: dict, seed: int
) -> Battle:
    effects = aggregate_effects(player.inventory, cfg.item_defs)
    skills = equipped_skill_defs(player, cfg.tianshu_skills)
    rng = random.Random(seed)
    return Battle(
        level_def=level_def,
        enemy_defs=cfg.enemy_defs,
        player=player,
        effects=effects,
        talisman_defs=cfg.talismans,
        quality_weights=cfg.quality_weights,
        skill_defs=skills,
        rng=rng,
        path_length=cfg.path_length,
    )


def play_level(
    cfg: GameConfig,
    player: PlayerState,
    saves: SaveManager,
    slot: str,
    level_id: int,
    seed: int,
    play_all: bool = True,
    max_attempts: int = 3,
) -> bool:
    """打一座关卡：失败自动重试（换种子），胜利结算并存档。返回是否最终通关。"""
    level_def = cfg.level_by_id(level_id)
    for attempt in range(1, max_attempts + 1):
        banner(f"关卡 {level_id}「{level_def['name']}」 第 {attempt} 次挑战（seed={seed}）")
        battle = make_battle(cfg, player, level_def, seed + attempt - 1)
        run_auto_battle(battle, play_all=play_all)
        if battle.status is BattleStatus.WON:
            report = on_victory(player, level_def, battle, cfg)
            print(f"  ✔ 胜利！结算：铜钱 +{report['copper']}，经验 +{report['xp']}")
            if report["first_clear"]:
                print(f"  ✔ 首次通关！解锁下一关：{report['unlocked_next'] or '（已全部通关）'}")
            if report["level_ups"]:
                print(f"  ✔ 升级！当前 Lv.{player.level}（生命上限成长 +10/级）")
            if report["drops"]:
                names = "、".join(cfg.item_defs[d]["name"] for d in report["drops"])
                print(f"  ✔ 阴阳两界收集：获得天材地宝【{names}】")
            if report["new_tianshu"]:
                names = "、".join(cfg.tianshu_by_id[t]["name"] for t in report["new_tianshu"])
                print(f"  ✔ 天书新解锁：【{names}】")
            saves.save(player, slot)
            print(f"  ✔ 进度已存档（{saves.path_for(slot)}）")
            return True
        else:
            report = on_defeat(player, battle, cfg)
            print(f"  ✘ 战斗失败……回收铜钱 +{report['consolation']}（失败可重试）")
            seed *= 7 + attempt  # 换种子重试
    return False


# ---------------------------------------------------------------- 鬼店

def visit_shop(cfg: GameConfig, player: PlayerState) -> None:
    shop = Shop(player, cfg)
    banner(f"{shop.shop_name}（铜钱：{player.copper}）")
    print(f"  掌柜：{shop.keeper_quote}")
    for entry in shop.stock():
        if entry["left"] <= 0:
            continue
        print(f"  [{entry['id']}] {entry['name']}（{entry['realm']}界） "
              f"{entry['price']} 铜钱  剩余 {entry['left']} 件 —— {entry['desc']}")


# ---------------------------------------------------------------- 脚本化演示

def demo(cfg: GameConfig, saves: SaveManager, slot: str, seed: int) -> int:
    print(LINE)
    print("  《遗弃之地》本地版 v{} —— 完整闭环演示".format(__version__))
    print("  符咒 / 天书 / 鬼店 / 阴阳两界 / 关卡推进 / 本地存档（全离线）")
    print(LINE)

    # 1) 新游戏
    step("① 新游戏（初始化玩家数据）")
    starters = [s["id"] for s in cfg.tianshu_skills if s.get("unlock") is None]
    if saves.exists(slot):
        saves.delete(slot)
        print(f"  （清除旧存档槽位 {slot}，重新开始）")
    player = saves.new_game(name="无名旅人", slot=slot, starter_tianshu=starters)
    print(f"  新游戏完成：{player.name}，初始铜钱 {player.copper}，"
          f"初始天书：{'、'.join(cfg.tianshu_by_id[t]['name'] for t in player.unlocked_tianshu)}")
    show_player(player, cfg)

    # 2) 关卡 1
    step("② 挑战关卡 1「荒村入口」（符咒手牌 + 天书技能实战）")
    if not play_level(cfg, player, saves, slot, 1, seed):
        print("  关卡 1 未能通关，演示中止")
        return 1

    # 3) 关卡 2（先消极应战演示"失败可重试"，再全力重试）
    step("③ 挑战关卡 2「乱葬岗」——先消极应战，演示失败与重试")
    level2 = cfg.level_by_id(2)
    battle = make_battle(cfg, player, level2, seed + 100)
    run_auto_battle(battle, play_all=False)  # 每回合只打一张牌 → 大概率漏怪失败
    if battle.status is BattleStatus.LOST:
        report = on_defeat(player, battle, cfg)
        print(f"  ✘ 消极应战失败！回收铜钱 +{report['consolation']}（失败可重试）")
        step("③b 整装备战，全力重试关卡 2")
        if not play_level(cfg, player, saves, slot, 2, seed + 101):
            print("  关卡 2 未能通关，演示中止")
            return 1
    else:
        # 消极策略居然赢了（平衡调校后可能出现）——照常结算
        report = on_victory(player, level2, battle, cfg)
        print(f"  （消极应战竟然获胜）结算：铜钱 +{report['copper']}")
        saves.save(player, slot)

    # 4) 鬼店购物
    step("④ 鬼店：用铜钱购买天材地宝（属性/能力加成立即生效）")
    visit_shop(cfg, player)
    shop = Shop(player, cfg)
    for item_id in ("it_lingzhi", "it_taibai", "it_hehuan", "it_youhun"):
        ok, msg = shop.buy(item_id)
        print(f"  购买 {item_id}：{msg}")
        if not ok:
            break
    show_player(player, cfg)

    # 5) 存档
    step("⑤ 存档（JSON 落盘，含版本号）")
    path = saves.save(player, slot)
    print(f"  已保存 -> {path}")
    print(f"  版本字段：v{SAVE_VERSION}")

    # 6) 模拟"关闭游戏重开"：全新 SaveManager 实例读档
    step("⑥ 模拟关闭重开：新建 SaveManager 实例读取存档（数据不丢）")
    reloaded_sm = SaveManager(saves.dir)
    player2 = reloaded_sm.load(slot)
    print(f"  读档成功：{player2.name} Lv.{player2.level} 铜钱 {player2.copper} "
          f"已通关 {player2.levels_cleared}")
    assert player2.to_dict() == player.to_dict(), "读档数据与存档前不一致！"
    print("  校验：读档数据与存档前完全一致 ✔")

    # 7) 继续推进：关卡 3、4、5（用读档后的玩家）
    step("⑦ 继续推进主线（关卡 3 → 4 → 5，鬼店补货）")
    for level_id in (3, 4, 5):
        if not is_unlocked(cfg.level_by_id(level_id), player2):
            print(f"  关卡 {level_id} 未解锁，跳过")
            continue
        if not play_level(cfg, player2, saves, slot, level_id, seed + level_id * 10):
            print(f"  关卡 {level_id} 多次挑战未通关（可稍后再来或先去鬼店强化）")
            break
        # 每过一关逛一次鬼店，把钱花掉（演示铜钱循环）
        shop2 = Shop(player2, cfg)
        for entry in shop2.stock():
            if entry["left"] > 0 and entry["price"] <= player2.copper:
                ok, msg = shop2.buy(entry["id"])
                if ok:
                    print(f"  鬼店补货：{msg}")

    # 8) 总结
    banner("演示结束 —— 最终玩家状态")
    show_player(player2, cfg)
    print(f"\n存档位置：{saves.path_for(slot)}")
    print("闭环完成：新游戏 → 战斗(胜/败重试) → 鬼店 → 存档 → 读档 → 继续推进 ✔")
    return 0


# ---------------------------------------------------------------- 手动模式

def interactive_battle(
    cfg: GameConfig, player: PlayerState, level_def: dict, saves: SaveManager, slot: str
) -> None:
    """手动回合制战斗：输入指令操作符牌与天书。"""
    seed = random.randint(0, 2**31 - 1)
    battle = make_battle(cfg, player, level_def, seed)
    print(f"\n进入关卡「{level_def['name']}」（seed={seed}）")
    print("指令：h 手牌 | s 战场 | p <n> 打出第n张牌 | e 天书/能量 | "
          "c <技能id> 发动天书 | n 结束回合 | a 自动本回合 | q 放弃战斗")
    print(f"初始手牌：{battle.hand.names()}")
    while battle.status is BattleStatus.RUNNING:
        cmd = input("> ").strip()
        if not cmd:
            continue
        parts = cmd.split(maxsplit=1)
        head = parts[0].lower()
        if head == "h":
            for i, c in enumerate(battle.hand.cards):
                print(f"  [{i + 1}] {c.name}（{c.quality}）—— {c.effect}")
        elif head == "s":
            print(f"  回合 {battle.round} 波次 {battle.wave_idx + 1}/{len(battle.waves)} "
                  f"生命 {battle.life}/{battle.life_max} 能量 {battle.energy}")
            for line in battle.enemy_lines():
                print(f"  {line}")
        elif head == "p":
            try:
                idx = int(parts[1]) - 1
            except (IndexError, ValueError):
                print("  用法：p <n>，n 为手牌序号（见 h）")
                continue
            ok, msg = battle.play_talisman(idx)
            print(f"  {msg}")
            for line in battle.log[-3:]:
                print(f"    {line}")
        elif head == "e":
            print(f"  元素能量：{battle.energy}")
            for s in battle.skill_defs:
                mark = "√" if battle.energy >= s["energy_cost"] else "×"
                print(f"  [{mark}] {s['id']} {s['name']}（{s['energy_cost']} 能量）{s['desc']}")
        elif head == "c":
            try:
                ok, msg = battle.cast_tianshu(parts[1].strip())
            except IndexError:
                ok, msg = False, "用法：c <技能id>（见 e）"
            print(f"  {msg}")
        elif head == "n":
            before = len(battle.log)
            battle.end_round()
            for line in battle.log[before:]:
                print(f"  {line}")
        elif head == "a":
            for msg in battle.auto_cast_tianshu():
                print(f"  · {msg}")
            battle.auto_player_phase()
            before = len(battle.log)
            battle.end_round()
            for line in battle.log[before:]:
                print(f"  {line}")
        elif head == "q":
            print("  放弃战斗（无奖励）。")
            return
        else:
            print("  未知指令（h/s/p/e/c/n/a/q）")

    if battle.status is BattleStatus.WON:
        report = on_victory(player, level_def, battle, cfg)
        print(f"\n  ✔ 胜利！铜钱 +{report['copper']}，经验 +{report['xp']}")
        if report["drops"]:
            names = "、".join(cfg.item_defs[d]["name"] for d in report["drops"])
            print(f"  ✔ 获得天材地宝：{names}")
        if report["new_tianshu"]:
            names = "、".join(cfg.tianshu_by_id[t]["name"] for t in report["new_tianshu"])
            print(f"  ✔ 天书新解锁：{names}")
        saves.save(player, slot)
        print("  ✔ 进度已自动存档")
    else:
        report = on_defeat(player, battle, cfg)
        print(f"\n  ✘ 战败……回收铜钱 +{report['consolation']}，可重新挑战")


def interactive_shop(cfg: GameConfig, player: PlayerState) -> None:
    shop = Shop(player, cfg)
    while True:
        print(f"\n{shop.shop_name}（铜钱：{player.copper}）—— 输入编号购买，b 返回")
        stock = [e for e in shop.stock() if e["left"] > 0]
        for i, entry in enumerate(stock):
            print(f"  [{i + 1}] {entry['name']} {entry['price']} 铜钱"
                  f"（余 {entry['left']}）—— {entry['desc']}")
        cmd = input("> ").strip()
        if cmd.lower() == "b" or not cmd:
            return
        try:
            entry = stock[int(cmd) - 1]
        except (ValueError, IndexError):
            print("  无效编号")
            continue
        ok, msg = shop.buy(entry["id"])
        print(f"  {msg}")


def interactive_tianshu(cfg: GameConfig, player: PlayerState) -> None:
    from game.tianshu import equip, unequip

    while True:
        print(f"\n天书（装备栏 {len(player.equipped_tianshu)}/3）—— "
              f"输入技能 id 切换装备，b 返回")
        for s in cfg.tianshu_skills:
            if s["id"] in player.unlocked_tianshu:
                mark = "已装备" if s["id"] in player.equipped_tianshu else "可装备"
                print(f"  {s['id']} {s['name']}（{s['energy_cost']} 能量）[{mark}] {s['desc']}")
            else:
                cond = s.get("unlock") or {}
                print(f"  {s['id']} {s['name']} [未解锁：{cond}]")
        cmd = input("> ").strip()
        if cmd.lower() == "b" or not cmd:
            return
        if cmd in player.equipped_tianshu:
            print(f"  {unequip(player, cmd)[1]}")
        elif cmd in player.unlocked_tianshu:
            print(f"  {equip(player, cmd, cfg.tianshu_skills)[1]}")
        else:
            print("  无效技能 id")


def interactive(cfg: GameConfig, saves: SaveManager, slot: str) -> int:
    print(LINE)
    print(f"  《遗弃之地》本地版 v{__version__} —— 手动模式")
    print(LINE)
    if saves.exists(slot):
        try:
            player = saves.load(slot)
            print(f"读取存档：{player.name} Lv.{player.level}")
        except SaveError as exc:
            print(f"读档失败：{exc}；将开始新游戏")
            starters = [s["id"] for s in cfg.tianshu_skills if s.get("unlock") is None]
            player = saves.new_game(slot=slot, starter_tianshu=starters)
    else:
        starters = [s["id"] for s in cfg.tianshu_skills if s.get("unlock") is None]
        player = saves.new_game(slot=slot, starter_tianshu=starters)

    while True:
        print(f"\n=== {player.name} Lv.{player.level} 铜钱 {player.copper} ===")
        print("[1] 玩家状态 [2] 挑战关卡 [3] 鬼店 [4] 天书装备 [5] 存档 [0] 退出")
        try:
            cmd = input("> ").strip()
        except EOFError:  # 管道输入结束 / Ctrl-D：安全退出并存档
            saves.save(player, slot)
            print("\n输入结束，已存档退出。")
            return 0
        if cmd == "1":
            show_player(player, cfg)
        elif cmd == "2":
            levels = unlocked_levels(cfg, player)
            for lv in cfg.levels:
                mark = "可挑战" if is_unlocked(lv, player) else "未解锁"
                cleared = "（已通关）" if lv["id"] in player.levels_cleared else ""
                print(f"  [{lv['id']}] {lv['name']}（{lv['realm']}界）[{mark}]{cleared}")
            try:
                level_id = int(input("关卡编号（b 返回）> ").strip())
            except ValueError:
                continue
            try:
                level_def = cfg.level_by_id(level_id)
            except Exception as exc:
                print(f"  {exc}")
                continue
            if not is_unlocked(level_def, player):
                print("  该关卡尚未解锁")
                continue
            interactive_battle(cfg, player, level_def, saves, slot)
        elif cmd == "3":
            interactive_shop(cfg, player)
            saves.save(player, slot)
        elif cmd == "4":
            interactive_tianshu(cfg, player)
            saves.save(player, slot)
        elif cmd == "5":
            path = saves.save(player, slot)
            print(f"  已保存 -> {path}")
        elif cmd == "0":
            saves.save(player, slot)
            print("已存档，退出。")
            return 0
        else:
            print("  无效指令")


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="《遗弃之地》本地版（离线原型）")
    parser.add_argument("--interactive", action="store_true", help="手动可玩模式")
    parser.add_argument("--seed", type=int, default=20261211, help="随机种子（复现用）")
    parser.add_argument("--slot", default="default", help="存档槽位名（默认 default）")
    parser.add_argument("--saves-dir", default=None, help="存档目录（默认 local/saves）")
    args = parser.parse_args(argv)

    cfg = GameConfig()
    saves = SaveManager(args.saves_dir)
    random.seed(args.seed)  # 全局种子仅影响手动模式的随机关卡种子

    try:
        if args.interactive:
            return interactive(cfg, saves, args.slot)
        return demo(cfg, saves, args.slot, args.seed)
    except (SaveError, ValueError) as exc:
        print(f"错误：{exc}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    raise SystemExit(main())