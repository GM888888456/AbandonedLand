# 遗弃之地（Abandoned Land）— 项目说明

> 项目代号：AbandonedLand-iOS
> 阶段：阶段一调查完成（可执行部分）；真机测试 BLOCKED。

## 一句话现状

官方 iOS 版**存在且已确认**（CN 区独占，v1.0.16，iOS 13.0+，免费+内购）；联网依赖与离线可行性**待真机断网实测**；当前**无合法可重签名 IPA**。

## 关键数据（已确认，来源 iTunes Lookup API）

| 项 | 值 |
|---|---|
| App ID | 6752552410 |
| Bundle ID | `com.hortor.yqzd` |
| 版本 | 1.0.16 |
| 最低 iOS | 13.0 |
| 体积 | 102,164,480 B（≈97.4 MiB） |
| 开发者 | Beijing Haotengchuangxiang Technology Co., Ltd. |
| 价格 | 免费 + App 内购买 |
| 语言 | 仅中文 |
| 设备 | iosUniversal（iPhone+iPad） |
| 上架/更新 | 2025-11-26 / 2026-11-09 |
| 地区 | 仅 CN |

## 文件导航

- `VERSION_INFO.md` — 版本与官方信息
- `SOURCES.md` — 来源清单（A–E 分级）
- `NETWORK_ANALYSIS.md` — 联网依赖调查框架与现状
- `OFFLINE_FEASIBILITY.md` — 离线化可行性（方案 A/B/C）
- `INSTALL_TESTS.md` — 安装/运行测试记录
- `SAVE_ANALYSIS.md` — 存档机制分析
- `ISSUES.md` — 问题清单与阻塞项
- `raw/` — 原始证据（API JSON、搜索快照）

## 阶段一结论

1. 满足计划书 2.2"官方 iOS 版本存在"前提。
2. 计划书 2.3（IPA 自签评估）：**阻塞**，无可重签名包。
3. 计划书 2.4（联网依赖）：框架已建，**真机实测 BLOCKED**。
4. 计划书 2.5（离线可行性）：**BLOCKED**，依赖联网实测。

## 下一步

- 真机到位后：安装 → 启动 → 断网对照测试 → 存档测试 → 更新本报告。