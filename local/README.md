# 《遗弃之地》(AbandonedLand) 本地版原型

> 中式民俗恐怖横版策略塔防 —— 可离线运行、可存档、有真实测试的 Python 3.10 本地原型。
> 仅标准库，零第三方依赖，零网络请求。
>
> 原版参考：App Store CN《遗弃之地》，Bundle `com.hortor.yqzd`，v1.0.16
> （调查记录见上级目录 `../README.md`、`../VERSION_INFO.md`、`../SAVE_ANALYSIS.md`）。

## 快速开始

```bash
cd local/

# 1) 运行全部测试（85 个用例）
python3 -m unittest discover -s tests -v

# 2) 脚本化演示完整闭环：
#    新游戏 → 打关卡(含失败重试) → 鬼店购物 → 存档 → 模拟重开读档 → 继续推进
python3 run.py

# 3) 手动可玩模式（菜单 + 回合制战斗指令）
python3 run.py --interactive

# 可选参数
python3 run.py --seed 42        # 指定随机种子（复现同一局）
python3 run.py --slot demo      # 使用非默认存档槽位
python3 run.py --saves-dir /tmp/x  # 自定义存档目录
```

存档位置：`saves/<槽位>.json`（默认槽位 `default` → `saves/default.json`）。
删除该文件即删档；`saves/.gitkeep` 保留目录结构。

## 已实现系统 ↔ 原版对应

| 本地版模块 | 原版系统 | 实现说明 |
|---|---|---|
| `game/talisman.py` + `data/talismans.json` | **符咒**：关卡内随机获得不同品质/类型法术 | 17 种符咒（火/水/土/风/木/雷），4 档品质权重抽取（凡60/灵25/仙12/神3）；`random.Random(seed)` 注入，完全可复现 |
| `game/talisman.py` (Hand/Deck) | **手牌管理** | 手牌上限（基础 5，天材地宝可 +1）、每回合抽 1、打出入弃牌堆、弃牌堆循环回收、上限溢出转弃牌 |
| `game/battle.py` | **战斗结算**：波次制横版塔防 | 敌人按波生成、沿 24 格路线推进、漏怪扣生命、击杀掉铜钱/能量；胜利掉奖励、失败可重试（回收 25% 铜钱保底） |
| `game/models.py` (能量) + `game/tianshu.py` | **天书**：局内积攒元素能量释放天书 | 每回合 +10 能量、击杀附加能量；天书技能消耗能量发动（五雷正法/玄冰冰棺/回春妙手/疾风步/财神赐福/风雷劫） |
| `game/shop.py` + `data/shop.json` + `data/items.json` | **鬼店**：铜钱购买天材地宝 | 7 种在售商品（限购/价格/阴阳界标签），购买即入背包并永久改变属性 |
| `game/level.py` + `data/levels.json` | **阴阳两界收集** | 10 种天材地宝：鬼店 7 种 + 关卡掉落 3 种（阳界/阴界标签）；掉落用战斗 rng，可复现 |
| `game/level.py` | **关卡推进**：主线关卡、通关解锁下一关 | 5 关（荒村入口→乱葬岗→阴涧木桥→古宅祠堂→鬼市深夜），`unlock_after` 链式解锁，可重复刷关 |
| `game/level.py` (经验/升级) | **成长**：天书技能树、属性成长 | 胜利得经验；升级生命上限 +10/级；天书按"通关数/玩家等级"条件解锁（最多装备 3 本） |
| `game/models.py` (PlayerState) | **玩家数据模型** | 等级、铜钱、已解锁天书、背包（天材地宝）、已通关关卡、击杀/战斗统计 |
| `game/save.py` | **存档**：本地玩家进度 | JSON 落盘 `saves/`，含 `version` 字段；原子写入（临时文件 + `os.replace`）；版本校验（拒绝读取更新版本的档）；迁移钩子预留 |
| `run.py` | 命令行演示 | 脚本化闭环演示 + 手动可玩模式 |

## 简化与桩（相对原版的取舍）

1. **回合制替代即时横版推进**：原版为实时横版（敌人持续移动、即时释放）；本地版简化为
   "玩家阶段（任意出牌/发动天书）→ 结束回合 → 敌人阶段"的回合制。路线用"位置 0→24"抽象，
   无精灵/动画。玩法框架（波次、路线、漏怪、符咒拦截）一致。
2. **符咒无释放消耗**：原版符咒释放可能消耗资源；本地版符咒免费但受手牌上限/牌库循环约束，
   元素能量专用于天书。两类资源分工明确，便于测试数值。
3. **天书技能树 = 条件解锁 + 装备栏**：原版技能树更复杂；本地版用
   `player_level / levels_cleared` 两类解锁条件 + 3 装备栏模拟"局外搭配"。
4. **鬼店为固定货架 + 限购**：无随机刷新、无议价/特殊事件。
5. **自动策略仅为演示/测试用**：`run.py` 的贪心 AI 用于演示闭环与测试确定性；
   手动模式（`--interactive`）才是真实游玩路径。
6. **无战斗中途存档**：存档保存局外进度（与原版一致：符牌手牌是局内临时状态，不跨局保存）。
7. **阴阳两界 = 物品/关卡的 realm 标签 + 收集背包**：未实现两界切换的场景玩法，
   保留"收集天材地宝"的核心（阴界关卡掉阴界物品）。
8. **数值为原型调校值**：敌人生成表、品质权重、价格均为可运行的初始平衡，非原版数据挖掘值。

## 测试

```bash
python3 -m unittest discover -s tests -v
```

85 个用例，覆盖：

- `test_save.py`：新游戏/读写往返/版本号/损坏档拒绝/未来版本拒绝/原子性/槽位管理（15 例）
- `test_talisman.py`：品质权重分布与可复现性、牌库/手牌边界、数据文件完整性（18 例）
- `test_battle.py`：波次生成、推进/冻结/减速、漏怪扣血、战败、符咒/天书效果、能量、
  同种子同结果（确定性）、胜负自动策略（27 例）
- `test_shop.py`：购买/铜钱不足/限购/效果汇总生效/库存一致性（9 例）
- `test_progression.py`：解锁门槛、胜利结算、升级、天书解锁与装备栏、掉落、
  存档重启连续性（16 例）

随机性全部通过注入 `random.Random(seed)` 保证可测；`run.py --seed` 可复现整局演示。

## 工程结构

```
local/
├── README.md            # 本文件
├── run.py               # 命令行入口（演示 + 手动模式）
├── game/
│   ├── __init__.py
│   ├── models.py        # 数据类：PlayerState/ItemEffects/TalismanCard/Enemy
│   ├── config.py        # 加载 data/*.json（惰性、只读）
│   ├── talisman.py      # 符咒池/品质权重抽取/牌库/手牌
│   ├── battle.py        # 战斗/波次结算/效果施加/自动策略
│   ├── shop.py          # 鬼店
│   ├── tianshu.py       # 天书解锁/装备
│   ├── level.py         # 关卡推进/胜负结算/掉落/升级
│   └── save.py          # JSON 存档（版本号 + 原子写入）
├── data/                # 全部游戏内容（数据驱动，可整体移植）
│   ├── talismans.json   # 17 符咒 + 品质权重
│   ├── tianshu.json     # 6 天书技能 + 解锁条件
│   ├── items.json       # 10 天材地宝（效果/价格/限购/阴阳界）
│   ├── shop.json        # 鬼店货架
│   └── levels.json      # 5 关卡 + 6 敌人 + 路线长度
├── saves/               # 运行时生成（*.json 不入库，.gitkeep 保留目录）
└── tests/               # unittest，85 例
```

## 移植路径

### → iOS (SwiftUI)

1. **数据层直接复用**：`data/*.json` 即内容模型，可原样放入 Bundle
   （`Codable` struct 与 `game/models.py` 字段一一对应）。
2. **逻辑层逐模块翻译**（均为纯函数/小类，无 IO 依赖）：
   - `talisman.py` → `TalismanService`（`GKRandomSource(seeded: true)` 替代 `random.Random(seed)` 保持可复现）
   - `battle.py` → `BattleEngine`（`ObservableObject`，`@Published` 状态驱动 SwiftUI 视图；
     回合制结构可直接映射为"玩家阶段/敌人阶段"状态机）
   - `save.py` → `SaveStore`（同格式 JSON 写入 `Application Support/`，版本号字段与
     迁移钩子原样保留，便于未来与原版 plist/SQLite 存档对照）
   - `level.py`/`shop.py`/`tianshu.py` → 各为独立 ViewModel 可单测（XCTest 对应现有 unittest 用例）
3. **横版表现层**：SwiftUI `TimelineView` +  Canvas 绘制路线与敌人位置（`Enemy.pos/path_length`
   已是归一化进度，可直接渲染）；如需即时制，把 `end_round()` 的敌人阶段拆成每帧 `dt` 推进即可，
   结算逻辑不变。
4. 现有 85 个测试用例即移植验收清单：每个用例在 Swift 侧应有等价 XCTest。

### → HTML5

1. `data/*.json` 用 `fetch` 加载（或内联为 JS 模块）；`config.py` → `ConfigLoader`。
2. 各模块直译为 ES Module 类；`random.Random(seed)` 用带种子的 PRNG
   （如 `mulberry32`，~10 行）替换，保持"同种子同局"的复现能力。
3. 战斗渲染：Canvas 2D 画路线/敌人/手牌 UI；回合制指令可直接做点击按钮
   （对应 `run.py --interactive` 的指令集：出牌/天书/结束回合）。
4. 存档：同 JSON 结构 → `localStorage`（单槽位）或 File System Access API（多槽位）；
   `version` 字段与迁移钩子原样保留。
5. 打包：无第三方依赖 ⇒ 无构建负担，Vite/esbuild 单入口即可；完全离线符合原版
   断网可玩目标（参见 `../OFFLINE_FEASIBILITY.md`）。

## 与原版的主要差异（摘要）

| 维度 | 原版 | 本地版 |
|---|---|---|
| 战斗形态 | 即时横版推进 | 回合制（玩家阶段/敌人阶段） |
| 符咒获取 | 关卡内随机（含品质） | 同：权重抽取 + seed 可复现 |
| 天书 | 技能树搭配 + 局内能量释放 | 条件解锁 + 3 装备栏 + 能量释放 |
| 鬼店 | 铜钱购天材地宝 | 同：固定货架 + 限购 |
| 阴阳两界 | 场景化收集 | realm 标签 + 掉落收集 |
| 存档 | 本地进度（格式未证实，见 ../SAVE_ANALYSIS.md） | JSON + 版本号 + 原子写入 |
| 联网 | 存在联网依赖（待真机验证） | 零网络请求，完全离线 |

## 已知限制

- 数值平衡为原型级：AI 演示可通关全部关卡；手动模式难度曲线待调。
- 无音频/动画/存档加密（原型范围外）。
- 原版真实数值（符咒伤害表、敌人属性、掉落率）未获取，均为自设调校值；
  待 IPA/攻略数据挖掘后可直接替换 `data/*.json` 而不动代码。