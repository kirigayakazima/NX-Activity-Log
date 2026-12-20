# NX-Activity-Log — 工作区说明

本工作区是 Nintendo Switch 上 NX-Activity-Log（活动日志插件）的诊断、魔改与发布目录。
数据来自实机 SD 卡（MTP 拉取）与本机 fork 源码。

## 目录结构

```
swtich/
├─ NX-Activity-Log/        fork 源码仓库（git，remote: kirigayakazima/NX-Activity-Log）
├─ releases/               各版本构建产物
│  ├─ v1-4701a9f/          流式导出修复版（含 CI workflow）
│  └─ v2-4023bca/          无账号会话显示修复版（当前部署在 Switch 上）
├─ snapshots/              从设备导出的 export.json 快照（按导出时间命名）
├─ analysis/               诊断脚本、报告、修复说明
├─ pull/                   从设备拉取的原始数据（配置、模拟器数据）
├─ reference/              上游源码、libnx 头文件、设备存档名单等参考资料
├─ tools/wpd/              WPD/MTP 命令行工具源码（枚举/删除/改名设备文件）
└─ atmosphere/             早期从 SD 卡拉取的金手指文件（历史遗留）
```

## 快速开始

```powershell
# 1) 从 Switch 拉取最新 export.json（应用内先点 Export）
#    目标目录：snapshots/export-<时间>.json

# 2) 审计游玩时长（自动取 snapshots 里最新的快照）
python analysis/playtime_audit.py

# 3) 查看原始导出结构/异常
python analysis/diagnose_activity_log.py

# 4) 存档目录与导出标题对照
python analysis/compare_installed_vs_export.py
```

## 版本与部署状态

| 版本 | 提交 | NRO 大小 | SHA-256（前16） | 状态 |
|---|---|---|---|---|
| v1 | `4701a9f` | 10,935,481 | `43633776FC3117FC` | 历史版本，已备份 |
| v2 | `4023bca` | 10,939,577 | `3DEDEF290CEEEB7A` | **当前部署在 Switch** |

上游 PR：[#31](https://github.com/zdm65477730/NX-Activity-Log/pull/31)（流式导出修复）、
[#32](https://github.com/zdm65477730/NX-Activity-Log/pull/32)（无账号会话显示）。

## 文档

- [分析报告](analysis/REPORT.md) — 2026-12-20 首轮诊断：旧快照、结构性漏记、PDM 断链、乱码标题
- [修复说明](analysis/FIX_NOTES.md) — v2 改动清单、构建/部署记录、验证步骤
- [PR 正文](analysis/pr27_body.md) — 上游 PR #32 的提交说明

## 注意

- `export.json` **不会自动刷新**，需在应用内 Settings → Export 手动导出。
- 模拟器（GBAStation/RetroArch/tico 等）的时长是**应用级前台时长**，不是单个 ROM 的游玩时长；
  按 ROM 的精确计时在模拟器自己的数据文件里（见 `pull/emulators/`）。
- 同一应用可能对应多个 title ID（例如 GBAStation 有 `01001F5010DFA001` 和 `0545E6F32C72A000`），
  插件按 title ID 分开显示，属正常现象。
