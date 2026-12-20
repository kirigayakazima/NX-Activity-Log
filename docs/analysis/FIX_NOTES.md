# NX-Activity-Log 魔改版 v2：修复"不弹用户选择的游戏不显示"

日期：2026-12-20　｜　fork：`kirigayakazima/NX-Activity-Log`　｜　分支：`custom/looma-build`

## 1. 这次改了什么（提交 `4023bca`）

针对上游 issue #27 同款问题：DNF、RetroArch、GBAStation、tico 这类**不弹"选择用户"**的应用/移植/模拟器，
Switch 的 PDM 全局事件日志里有它们的 `Launched / Gained Focus / Lost Focus / Closed`，但**没有任何
`Account Login / Logout`**。旧版插件因此在两处把它们丢掉：

1. `PlayData::readPlayDataFromPdm` 只记录事件；`getPDSessions` 要求会话里出现"当前用户"的账号事件才收，
   无账号事件的会话整段被丢 → All Activity / Recent Activity / Details 都算不出时长、启动次数为 0。
2. 标题列表 `Utils::NX::getTitleObjects` 只从"按账号玩过"的 `pdmqryQueryAccountPlayEvent` 收集 titleID，
   这些标题连列表都进不了，更不会被导出。

v2 的改法（6 个文件，+134/−65）：

| 文件 | 改动 |
|---|---|
| `Application/source/nx/PlayData.cpp` | `getPDSessions` 重写：以 `Launched` 起、下一个 `Closed` 或下一个 `Launched`（崩溃）/日志末尾为界，扫描会话内全部事件；**只要会话里出现过账号事件就必须匹配当前用户，一个账号事件都没有的会话则对所有用户可见**（官方建议：这类会话不属于任何账号，每个用户都能看到）。同时保留日志末尾未收尾的悬挂会话。`readPlayDataFromPdm` 把全局事件里见过的每个 titleID 存入 `playedIDs`。`getStatisticsForUser` 在某账号无统计时回退到全机统计 `pdmqryQueryPlayStatisticsByApplicationId`，再回退到导入摘要——这样 All Activity 的"首次/最后游玩"不再显示 1970。 |
| `Application/include/nx/PlayData.hpp` | 新增 `playedIDs`、`getPlayedTitleIDs()` 声明。 |
| `Application/source/utils/NX.cpp` / `include/utils/NX.hpp` | 抽出 `getInstalledTitleIDs()`；新增 `getTitleObjects(users, extraPlayedIDs)` 重载：把全局事件里出现、**且已安装**（`nsListApplicationRecord`）但不在账号列表里的 titleID 补进标题列表；重复的不加。系统 applet（相册、hbmenu 等）不在已安装应用列表里，不会混进来。旧签名保留并转发。 |
| `Application/source/Application.cpp` | 初始化标题列表时调用 `getTitleObjects(app->users, app->playdata_->getPlayedTitleIDs())`。 |
| `Application/source/ui/screen/Details.cpp` | 事件明细里 `events[i-1]` / `events[i+1]` 加边界检查（无账号事件的会话不再出现 `Account_Active/Inactive` 邻居）。 |

**未改动**：`readPlayDataFromPdm` 里 `pdmqryQueryPlayStatisticsByApplicationId` 用的是 `flag=false`，与上游其它查询一致；
`getPlayEvents` 的 OutFocus 去重、导出 JSON 的流式写入等 v1 修复原样保留。没有新增配置开关——默认即生效。

## 2. 构建与部署记录

| 项 | 值 |
|---|---|
| 提交 | `4023bca83544842152aeb91ab1b66e9b076779db`（`custom/looma-build`，已推送 origin） |
| GitHub Actions run | [50593651650](https://github.com/kirigayakazima/NX-Activity-Log/actions/runs/50593651650) — success（Build / Verify / Upload 全过） |
| 产物 artifact | id `17352354371`，`NX-Activity-Log-nro.zip` 4,831,110 B（`custom-build/v2/`） |
| 新 NRO | 10,939,577 B，SHA-256 `3DEDEF290CEEEB7A84D9C9622587E7FB649D7C53C25AC48581A71FBCB0B91489` |
| 旧 NRO（v1，4701a9f） | 10,935,481 B，SHA-256 `43633776…D2D8225`，备份在 `backup/switch/NX-Activity-Log/NX-Activity-Log.nro.20261128-4701a9f` |
| 写入设备 | `/switch/NX-Activity-Log/NX-Activity-Log.nro`，拉回校验哈希与 CI 产物一致 |
| 设备上的 `export.json` | 未动（仍是 11-28 旧快照；需在应用内重新 Export） |

写入办法：把新 NRO 先传成 `NX-Activity-Log.new.nro`（DBI 的 MTP responder 不允许覆盖同名文件，直接 CopyHere 会被忽略），
再用 `tools/wpd/wtool.exe`（WPD COM，见下）删旧 NRO 与探针、把新文件改名回 `NX-Activity-Log.nro`。

## 3. 工作区布局

```
D:\CodePackage\swtich\
├─ NX-Activity-Log\        fork 源码仓库（原 D:\CodePackage\Persoanl\NX-Activity-Log，已挪入本工作区）
├─ releases\v1-4701a9f\    v1 产物：NRO、artifact zip、补丁、改动文件快照、部署前备份
├─ releases\v2-4023bca\    v2 产物：NRO + artifact zip（当前设备版本）
├─ snapshots\              export.json 快照（export-20261128-2201.json / export-20261220-1603.json）
├─ analysis\               诊断/审计脚本、REPORT.md、本文件、pr27_body.md
├─ pull\                   设备原始数据（config、emulators/GBAStation|tico、atmosphere 日志）
├─ reference\              上游 v1.6.0 源码、libnx pdm.h、设备存档名单、v1 导出改动快照
└─ tools\wpd\src\          wtool.cpp / build.bat（WPD/MTP 枚举、删除、改名）
```

脚本均为路径无关：默认读取 `snapshots/` 中最新的 `export-*.json`，也可显式传入路径。

## 4. 使用与验证

1. 在 Switch 上重新打开 NX-Activity-Log（确保跑的是新 nro：10,939,577 B）。
2. **All Activity**：DNF（`地下城与勇士`/`DNF` 等已安装条目）、RetroArch、GBAStation、tico 等应出现在列表里，
   有游玩时长与启动次数；**Recent Activity** 的当日/当月/当年统计与柱状图会计入这些会话；点进 **Details** 可见会话明细。
3. 这些"未分配"会话对每个用户都可见（它们本来就不属于任何账号）；其它账号绑定会话仍只在其所属用户下显示，不会串号。
4. 重新执行一次 **Export** 生成新 `export.json`：上述标题会出现，`events` 里只有 `Launched/Gained Focus/Lost Focus/Closed`、没有账号事件——这是正常的。
5. 已知限制：`log_policy != All` 的 applet、titleID 为 0 的事件仍按上游逻辑忽略；曾玩过但已卸载且不在已安装列表的自制程序不会出现（与官方"只补已安装"一致）；历史 PDM 数据中此前被丢弃的无账号会话会在新版本加载后直接显示出来（它们一直在全局日志里），无需重玩。

## 6. 实机验证（2026-12-20 16:03 导出快照）

设备上换成 v2 后重新导出，`snapshots/export-20261220-1603.json`（571,471 B）与旧快照
`snapshots/export-20261128-2201.json`（274,231 B）对比：

| 项目 | 11-28 旧快照 | 12-20 新快照 |
|---|---|---|
| 标题数 | 70 | 81 |
| 事件数 | 1,119 | 2,468 |
| 启动次数（summary 合计） | 169 | 358 |
| 时长合计 | 47h48m17s | 78h02m46s |

- 新增 11 个标题、116 次启动、15h52m01s：tico、RetroArch、GBAStation（两条 title ID）、
  地下城与勇士、地下城与勇士 联机版、WoPlay 模拟器、新剑侠情缘，以及 sphaira / hbmenu / 自身等已安装 homebrew。
- 20 个旧标题补回 73 次启动、14h22m28s —— 这些是 PDM 里一直存在、但旧版因无账号事件而丢弃的会话。
  例：星之卡比 Wii 豪华版 2→13 次、669→6,574 s；终将凋零的镜花 1→7 次、8→9,213 s。
- 校验：旧标题中"带账号事件的会话"合计与旧摘要一致（仅保留已知的 1–17 s 取整差与
  Labyrinth of Refrain 的启动计数口径差）；11 个新标题的 summary 与逐段专注时长重算全部相等。
- 13 段会话缺少 `Closed` 收尾（崩溃/日志截断），时长仍按 `Gained Focus → Lost Focus` 正确计入。

复跑：`python analysis/playtime_audit.py`