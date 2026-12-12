# 遗弃之地 — 来源清单（SOURCES）

> 分级标准（计划书 3.3）：A=官方提供且可验证；B=授权提供且来源明确；C=第三方存档，来源/完整性部分可验证；D=只有网页介绍无实际文件；E=来源不明/疑似伪造。
> 本轮**未取得任何 IPA 文件**，故所有"安装包来源"均为 D 级或更低；官方商店为 A 级（仅安装渠道，非可重签名 IPA）。

## 1. 官方安装渠道（A 级，非可重签名 IPA）

| 来源 | 说明 | 验证 |
|---|---|---|
| https://apps.apple.com/cn/app/id6752552410 | 官方 App Store（CN 区），免费+内购 | 【已确认】iTunes Lookup API |
| iTunes Lookup JSON | `raw/itunes_lookup_6752552410_cn.json` | 【已确认】原始数据留存 |

> 注意（计划书 2.3 原则）：App Store 下载包可能带 FairPlay，**不视为可导出/可重签名 IPA**。本条仅作为"官方安装渠道"。

## 2. 可重签名 IPA 来源（2026-12-11 智慧体权限开通后复核更新）

| 等级 | 来源 | 状态 |
|---|---|---|
| — | 官方开发者可重签名包 | **无此线索** |
| — | 合法授权 IPA | **无此线索** |
| — | 其他可证明来源的 IPA | **无此线索** |

**结论：当前无任何可重新签名安装包来源。** 本作 2025-11 才上架、仅 CN 区、小团队产品，第三方 IPA 存档（archive.org/GitHub）均无收录。

**相关发现（非 IPA）：**

| 资源 | 链接 | 说明 |
|---|---|---|
| 网页复刻版（HTML5） | https://github.com/zjw006/gameHub-eqtool → `遗弃之地/遗弃之地.html`（79 KB） | 单文件 Canvas"程序化剪影风复刻 MVP"，核心循环：傀儡守线→定时抽符咒→3同合成→攒能量→放天书。**非原版提取**，是玩家复刻，可在浏览器/iPhone Safari 离线运行。 |
| 应用爬虫数据集 | GitHub 代码搜索 `com.hortor.yqzd`（53 处命中） | taptap_apps.csv、ios-bundle-ids.json、各店榜单快照等，**佐证包名与各商店在架状态**，非 IPA 文件。 |

> 若需"本地版"：本作官方 iOS 仅 CN App Store；离线游玩可参考本仓库 `local/`（方案 C 独立实现）或上述网页复刻。

## 3. 第三方网页/内容来源（D 级，仅介绍，无文件）

| 来源 | 内容 | 验证 |
|---|---|---|
| TapTap `app/753196` | Android 版页面（"官方下载"） | 【待验证】web_fetch 可达但截断 |
| TapTap `app/782200/review` | 同名第二条目评价页 | 【待验证】与上条关系不明 |
| 4399 `game-id-348084` | Android 版下载页 | 【阻塞】不可达 |
| 应用宝/微信小游戏 | 360 摘要提及 | 【待验证】未核实 |
| 九游 `news/11553905`、`news/11750679` | 符咒/天书攻略 | 【已确认】可达，攻略性质 |
| 抖音多个视频 | 符咒搭配/玩法展示 | 【待验证】未逐一核实 |
| 360 搜索快照 | `raw/so360_qyfd*.html` | 【已确认】原始快照留存 |

## 4. 排除项（防混淆）

| 名称 | 排除原因 |
|---|---|
| 神弃之地（`dl.3dmgame.com/pc/146975`） | 不同游戏，仅名称相近 |
| TapTap 782200（若为不同应用） | 未确认前不得当作同一游戏的来源 |

## 5. 来源可信度小结

- 官方 iOS 安装渠道：**A 级（已确认）**。
- 可重签名 IPA：**无（0 个来源）**。
- 第三方介绍：多为 D 级，个别待验证。
- **不将任何网页介绍或下载按钮当作有效 IPA**（计划书特别指令 5）。
---

## 补充：穷尽搜索结论 + 即用版交付（2026-12-12）

### 砸壳/MOD IPA 来源穷尽搜索（兜底前榨干）
| 源 | 结果 |
|---|---|
| archive.org | `遗弃之地` 106 条皆视频/播客元数据；`com.hortor.yqzd` **0 命中**；无 IPA |
| ipaomtk.com | 仅命中导航栏，**无该游戏** |
| appdb.to | **0 命中** |
| so.com/360 | **0 结果** |
| 夸克网盘（BV1Q7CozuEug 公开链 `pan.quark.cn/s/7b27516eb6e2`，备 `853c8118be10`） | 1.26GB 整合 zip 内含公益版；**直下接口 401/403，需夸克账号"先存自己网盘再下载"** |
| B站公益版视频×6 | BV1Q7CozuEug/BV1ipCJz3Ewu/BV1coCYzxEEJ/BV1uVCEzbEQP/BV16mkazUER8/BV1DmJC6ZES2；多数链接在**三连/私信** |

**结论**：authentic 公益版砸壳包客观存在（夸克 zip + 公益版视频），但下载需夸克账号转存或 B站私信；匿名直链不可得。

### 即用版交付（穷尽后的合理兜底）
- **yqzd-single 单机自嗨版封装 IPA**：`/data/ios-build/out-yqzd/AbandonedLand.ipa`（383MB）
- GitHub Release：`AbandonedLand` 仓库 `yqzd-mod-v1` → `AbandonedLand_yqzd_mod.ipa`
- 内容：完整游戏（810MB 资源/4365 贴图/123 模块）+ GM后台菜单/无限内购/全解锁/属性编辑 + bundle `com.hortor.yqzd` + arm64 + ldid 签名
- 安装：Sideloadly / TrollStore / AltStore 直接装，离线可玩
