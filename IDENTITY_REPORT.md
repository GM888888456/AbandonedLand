# 《遗弃之地》游戏身份确认报告

> 规格书依据：用户《三款目标游戏身份识别与 iOS 移植项目》。本报告为"先身份确认"阶段交付物。
> 数据采集：2026-12-12（Asia/Shanghai）。证据来源标注于每项。

## 一、身份确认（含证据）

| 项 | 值 | 证据来源 |
|---|---|---|
| 游戏名称 | 遗弃之地 | App Store CN id6752552410 |
| 开发/发行 | **豪腾创想**（Beijing Haotengchuangxiang Technology Co., Ltd.） | iTunes Lookup API `sellerName`；与用户规格书"豪腾创想"一致 |
| Bundle ID | `com.hortor.yqzd`（`hortor`=豪腾品牌，`yqzd`=遗弃之地拼音） | iTunes Lookup API |
| 当前版本 | **1.0.16**（更新 2026-11-09） | iTunes Lookup API |
| 最低 iOS | 13.0 | iTunes Lookup API |
| 体积 | 102,164,480 B（≈97.4 MiB） | iTunes Lookup API |
| 价格/分级 | 免费 + App 内购买；12+ | iTunes Lookup API |
| 设备 | `iosUniversal`（iPhone+iPad），横屏 | iTunes Lookup API + yqzd-single `app-config.json` `landscapeRight` |
| 地区 | **仅 CN 区**（US/HK/TW/JP 均无） | iTunes Lookup API 多区查询 |
| 引擎 | **Cocos Creator 3.x** | yqzd-single `source/hortor/env.js`：`APP_ENGINE="cc3"` |
| 运行形态 | 微信小游戏结构（`APP_HOST="mini-game"`、subPackages、MiniGameCommon 插件） | yqzd-single `app-config.json` |
| 截图/图标 | 官方 10 张截图 + 图标（mzstatic） | iTunes Lookup `screenshotUrls`/`artworkUrl512` |

**官方商店页**：https://apps.apple.com/cn/app/id6752552410

## 二、身份特征核对（对照规格书）

| 规格书特征 | 核实结果 | 证据 |
|---|---|---|
| 黑白剪影美术风格 | ✓ | 商店描述"黑白剪影+中式皮影"；网页复刻版程序化剪影风 |
| 中式皮影戏角色设计 | ✓ | 商店描述"主角和首领怪物皆为提线皮影" |
| 民俗轻恐怖题材 | ✓ | 商店描述"中式民俗恐怖题材""民俗轻恐怖" |
| 主角为修法者 | ✓ | yqzd-single `initial-role.json` 角色名"单机修法者" |
| 火/水/风/地元素符咒 | ✓ | 九游攻略：火符(高伤)/水符(减速)等；符咒系统 |
| 随机获取不同品质符咒 | ✓ | 商店描述"随机获得不同类型、不同品质的法术" |
| 元素行动点释放天书技能 | ✓ | 商店描述"积攒元素能量，释放携带的各类天书" |
| 鬼店/天材地宝/局外养成 | ✓ | 商店描述"鬼店消耗铜钱购买天材地宝"；yqzd-single 模块 `item_dynamic_res`、build-status"ghost shop" |
| 横版路线防守+怪物进攻 | ✓ | 商店描述"横版策略塔防"；网页复刻"傀儡守线" |
| **鬼仆**（用户点名） | ✓ **已证实** | yqzd-single `ui_pet`/`ui_stitch_soul`/`ui_pill` 模块 `import/*.json` 解码含"鬼仆" |
| **三尸**（用户点名） | ✓ **已证实** | `ui_desire` 数据原文"再供奉x次，必获得紫色三尸""镶嵌贪嗔痴三尸"→ **贪/嗔/痴三尸**，供奉/奉香上供获得 + 镶嵌养成（配套灵台/舍利/洗练） |
| **傀儡**（战斗单位） | ✓ **已证实** | `ui_desire` 数据"傀儡普攻频率""傀儡攻击"；build-status"free puppet cultivation upgrades" |

> 检索方法备注：GitHub 代码搜索对"鬼仆/三尸"报 0 为**假阴性**（中文在 JSON 资源内且 Unicode 转义，未被代码索引）；改为下载 `cdn/remote/<mod>/import/*.json` 解码 `\uXXXX` 后全部命中。

**结论：身份完全吻合规格书，且用户点名的鬼仆/鬼店/三尸/傀儡均已用真实数据证实，确认为目标游戏。**

## 三、严格区分（不是什么）

| 排除项 | 说明 |
|---|---|
| 其他同名塔防游戏 | 未误认；本作唯一对应 id6752552410 |
| 普通传统塔防 | 本作是"符咒卡牌+横版路线防守+局外养成"混合，非纯传统塔防 |
| **网页小游戏仿制版** | ⚠️ 规格书警示项。GitHub `zjw006/gameHub-eqtool/遗弃之地.html` 是"程序化剪影风复刻 MVP"（玩家仿制，**非原版**）。`EthanYang-hub/yqzd-single` 含真实 `hortor/` 开发者源码 + Cocos 引擎 + 真实数据（`initial-role.json`、鬼仆/三尸/傀儡/鬼店专有系统数据）——**可判定为真实游戏的离线单机（全解锁）构建，非凭空仿制**；但它是"单机自嗨版"魔改构建，**仍非官方 iOS 二进制**，官方原版以 App Store v1.0.16 为准 |
| 神弃之地 | 不同游戏（名称相近），已排除 |

## 四、技术调查（规格书第五节 10 点）

1. **官方 iOS 版本**：存在，CN 区 v1.0.16（iTunes API 确认）。
2. **能否获得原版 IPA**：App Store 下载包带 FairPlay，**非可直接重签名 IPA**；需凭已购 Apple ID 经 iMazing/Appdb/Sideloadly 提取。
3. **Apple 购买记录/官方渠道重取**：免费+内购，已购记录可经 Apple ID 重新下载。
4. **可验证原版安装包**：官方 IPA 需上述提取；第三方 yqzd-single 为 Cocos 网页构建（含真实源码/数据，非 IPA）。
5. **引擎**：Cocos Creator 3.x（`cc3`）。
6. **服务器/账号/在线依赖**：商店含 IAP 与"活动/竞技"类模块（yqzd-single 模块列表含 ui_arena/ui_activity/ui_legion 等），**疑似含在线要素**；离线可行性待真机断网实测（见 NETWORK_ANALYSIS）。
7. **离线运行**：yqzd-single 为"单机自嗨版"（offline、全解锁），证明该作**可离线游玩**；官方 iOS 版离线程度待实测。
8. **存档/数据迁移**：本地存档（yqzd-single `initial-role.json`：gold/diamond/fightPower/level/bag）；官方 iOS 存档机制待真机确认。
9. **现代 iOS 运行**：最低 iOS 13.0，现代 iPhone（iOS 13+）可直接官方安装运行。
10. **是否需重编译/兼容层/完整移植**：官方版**无需**（直接安装）；仅当走第三方 Cocos 构建移植 iOS 时才需 Cocos 原生导出或重编译。

## 五、移植方案（按规格书优先级）

| 优先级 | 方案 | 可行性 | 说明 |
|---|---|---|---|
| **P1 官方原版 IPA** | CN App Store 购买→提取 IPA→自签 | **高（首选）** | 官方 v1.0.16 原生 iOS，画面/音效/玩法/存档最完整；需 Apple ID + 提取工具 |
| P2 自签+兼容修复 | 提取 IPA 后 Sideloadly/企业签重签 | 高 | 最低 iOS 13.0，现代设备无兼容问题 |
| P3 安卓/Cocos 移植 | yqzd-single（Cocos3）导出 iOS 原生 | 中 | Cocos Creator 可导出 iOS 原生工程；需甄别 yqzd-single 是否完整原版导出 |
| P4 其他平台 | — | 低 | 未见其他平台官方版本 |

**推荐：P1（官方原版 IPA 提取 + 自签）**，最符合"保留原版画面/音效/玩法/存档"目标。

## 六、预计工作量与难度

- P1 官方 IPA 提取+自签：**低-中**（工具成熟；难在取得可重签名包与真机验证）。
- P3 Cocos 移植：**中-高**（需 Cocos Creator 工程与原生导出）。

## 七、已知风险与对策

| 风险 | 对策 |
|---|---|
| 官方 IPA 带 FairPlay，重签后个别校验异常 | 开罗/豪腾类单机内购游戏通常可正常重签；异常时改用 TrollStore/企业签 |
| yqzd-single 是否官方原版导出存疑（规格书警示网页仿制） | 以官方 iOS IPA 为准；yqzd-single 仅作源码/数据参考，需甄别 |
| 在线要素（竞技/活动/军团）离线不可用 | 属正常限制，记录即可；核心单机玩法离线可玩（自嗨版已证明） |
| 仅 CN 区上架 | 需 CN 区 Apple ID |
| 无真机无法实测断网/存档 | 待 iPhone 到位按 NETWORK_ANALYSIS/INSTALL_TESTS 实测 |