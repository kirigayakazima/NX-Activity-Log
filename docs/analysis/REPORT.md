# NX-Activity-Log 诊断报告（Switch 实机拉取快照）

数据来源：2026-12-20 14:07 起通过 MTP 从已连接 Switch（<device-serial>）的 SD 卡拉取。

## 1. 已拉回工作区的文件

| 设备路径 | 本地路径 | 大小 |
|---|---|---|
| `/switch/NX-Activity-Log/NX-Activity-Log.nro` | `pull/switch/NX-Activity-Log/NX-Activity-Log.nro` | 10,935,481 B |
| `/switch/NX-Activity-Log/export.json` | `pull/switch/NX-Activity-Log/export.json` | 274,231 B |
| `/config/NX-Activity-Log/hidden.conf` | `pull/config/NX-Activity-Log/hidden.conf` | 0 B |
| `/config/NX-Activity-Log/adjustments.conf` | `pull/config/NX-Activity-Log/adjustments.conf` | 0 B |
| `/config/sphaira/playlog.ini` 等 | `pull/config/sphaira/` | 交叉验证用 |

NRO 内嵌版本串 `v1.6.0`，SHA-256 `43633776…D2D8225`，与 GitHub Actions 构建产物**逐字节一致** → 设备上装的就是你自己的魔改版（fork `kirigayakazima/NX-Activity-Log`，`custom/looma-build` @ `4701a9f`，含修复 `71c919a`），不是官方 release 原包。详见第 6 节。

隐藏名单与时长修正文件均为空 → 不是隐藏/改时长导致的。

## 2. 结论一：export.json 是 11 月 28 日的旧快照（最直接原因）

- `exportVersion = 1.6.0`，`exportString = November 28 2026, 22:01:09`，`exportTimestamp = 1795874469` = **2026-11-28 22:01:09 +08**。
- 文件内最后一条事件：**2026-11-28 18:20:14** Lost Ruins `Account Logout`。导出时间距最后事件 3h40m55s。
- 到检查时（12-20 14:18）文件已 **21 天 16 小时**未更新。
- sphaira `playlog.ini` 显示 12-20 14:05:21 启动过 `/switch/NX-Activity-Log/NX-Activity-Log.nro`（随后 14:06:44 启动 DBI），但 exportTimestamp 仍是 11-28 → **启动插件不会自动重写 export.json，导出是应用内手动操作**（上游 ExportJob 直接把整个 JSON 重写到该路径）。
- 因此 11-28 18:20 之后的所有游玩都不会出现在这份文件里，哪怕 PDM 里已有记录。

## 3. 结论二：插件本身对"未被账号关联的会话"是结构性丢弃（真正的漏记）

上游 v1.6.0 源码（`analysis/upstream/`，与 master 同名文件哈希一致）：

- `Application/source/utils/NX.cpp::getTitleObjects`：标题列表先由 `pdmqryQueryAccountPlayEvent` 收集"有账号游玩事件"的 titleID；`nsListApplicationRecord` 的已安装列表只用来标记 installed。未按用户启动、无账号事件的游戏根本不会进入 `app->titles`，后续也不会被导出（上游 issue #27 正是此问题）。
- `Application/source/nx/PlayData.cpp::getPDSessions`：以 `Applet_Launch` 开头向后扫描，只有命中 `Account_Active / Account_Inactive` 且 `userID == 当前用户` 才置 `userID_c = true`；结束时要求 `time_c && titleID_c && userID_c` 才产出会话。**没有 Account Login/Logout 的整段会话被丢弃**，`getPlayEvents` 与 `getRecentStatisticsForTitleAndUser` 都依赖它。
- `readPlayDataFromPdm`：`log_policy != PdmPlayLogPolicy_All` 的 applet 事件直接 `continue`；titleID 为 0、account type==2 也丢弃。
- `ExportJob::work`：`getRecentStatisticsForTitleAndUser(...)->launches != 0`（插件扫事件）或 `getStatisticsForUser(...)->launches != 0`（官方 PDM 统计）任一成立才输出；`summary.firstPlayed/lastPlayed` 取官方 PDM 字段，`summary.playtime/launches` 取插件扫描结果。

### 3.1 与实机存档目录的对照

- `Saves/Installed games` 共 **105** 个游戏存档目录（另有 Uninstalled games 一批）；其中归属 **Yuna** 的 **89** 个。
- export.json 只有 **1 个用户 Yuna、70 个标题**（69 个可读名 + 1 个乱码名）、**1,119 条事件**。
- 69 个可读标题中 68 个能在 Yuna 存档目录精确对上名（另 1 个仅标点差异：`繁花落舞恋如樱-Re:BIRTH-` ↔ 存档目录 `…-ReBIRTH-`；`探灵直播2` 存档目录对应的是另一个条目，export 只有 `探灵直播` 0100E45014338000）。
- Yuna 存档目录里有、但 export.json 中**完全没有对应条目**的（去掉重复与纯 homebrew 启动器后）主要是：

| 类别 | 目录名 |
|---|---|
| 零售/移植游戏 | 守夜人：长夜、夏日彼方 beyond、GUILTY GEAR -STRIVE-、圣兽之王、亰都ザナドゥ -桜花幻舞-、SINce Memories 星穹之下、始于谎言的夏日恋情、STEINS;GATE ELITE、新剑侠情缘、探灵直播2、主播女孩重度依赖 |
| 自制/模拟器/移植壳 | GBAStation（2 个目录）、tico（2 个）、Retroarch / RetroArch（2 个）、Dungeon & Fighter / DNF |

（存档目录存在只证明该游戏以 Yuna 身份初始化过存档；它没有 export 条目与"无账号事件被过滤"的机制完全吻合，但具体哪几款确实玩过需以实机为准。像 RetroArch/GBAStation/tico/DNF 这类不弹用户选择的 forwarder/移植，正是 issue #27 点名的情形。）

## 4. 结论三：PDM 事件本身也有断链，导出摘要随之算错

事件类型总计（70 标题）：

| 类型 | 条数 |
|---|---|
| Launched | 167 |
| Closed | 165 |
| Account Login | 169 |
| Account Logout | 167 |
| Gained Focus | 226 |
| Lost Focus | 225 |

`summary.launches` 合计 169，与 `Account Login` 条数逐标题全部相等；但实际 `Launched` 只有 167、`Closed` 165。`summary.playtime` 合计 **172,097 s = 47h48m17s**；按 "每个 Gained Focus → 下一个 Lost Focus" 计算的事件跨度合计 **178,881 s = 49h41m21s**，净差 **6,784 s**。

### 4.1 Cult of the Lamb（01002E7016C46000）——最严重的断链

- 2026-07-25 当天事件：`18:34:00 Launched` → `18:34:04 Gained Focus` → `18:34:08 Account Login` → 直到 `20:26:48 Launched`、`20:26:57 Account Login`、`20:33:49 Account Login`，中间**没有**任何 Lost Focus / Account Logout / Closed。
- 全标题：Launched 14、Closed 12、Login 14、Logout 12、Gained Focus 18、Lost Focus 17 → 两次启动未正常收尾，一段 Gained Focus 悬挂。
- `summary.playtime = 14,022 s`（3h53m42s）只等于干净配对的专注区间之和；把悬挂区间按到下一个 Lost Focus 计入则为 20,859 s，**少算 6,837 s ≈ 1 小时 53 分 57 秒**。这也是全库净差 6,784 s 的主要来源（其余 7 个标题摘要反而比配对值大 1–17 s，合计 +53 s，见下）。

### 4.2 Labyrinth of Refrain: Coven of Dusk（010058500B3E0000）

- `summary.launches = 4`，但事件只有 2 个 `Launched`、2 个 `Closed`，却有 4 组 `Account Login/Logout`；每次启动内出现 `Login → Logout → Login` 紧挨着、Gained Focus 却跨过 Logout 才 Lost Focus 的交错序列（10-18 11:20:55、11:25:48 两处）。
- `summary.playtime = 174 s`，按 Gained→下一 Lost 求和也是 174 s，但按严格成对只算得 43 s；事件顺序本身错乱，摘要口径掩盖了异常。

### 4.3 其他摘要与配对值的小偏差（+53 s）

黑色巫术 +14 s、DARK SOULS: REMASTERED +6 s、BLUE REFLECTION Quartet +7 s、NinNinDays2 +17 s、甜心魅魔的日常 +3 s、NinNinDays +1 s、泽诺尼亚 1 +5 s。量级是秒级，属于摘要口径/取整差，不影响结论。

### 4.4 时间戳异常（非漏记，但会影响对账）

- `clockTimestamp - steadyTimestamp` 的偏移在全库不是常数，出现 3 次跳变：-587 s（06-21 00:13→15:57）、-66 s（07-26 11:06→16:15）、-160 s（10-18 11:03→11:20）→ 主机实时钟在历史中被 NTP/手动调整过；时长统计应使用 steadyTimestamp。
- 官方 `firstPlayed` 普遍比首个 `Launched` 晚 1–61 s（官方是登录/聚焦时刻），`lastPlayed` 比最后事件早 0–2 s；属于定义差异。全部 70 个标题官方首末时间都落在保留事件的首尾之内，没有"官方说玩过但一条事件都没有"的标题。

## 5. 结论四：超级马力欧兄弟 惊奇 被记录了，但标题名损坏

- `id = 010015100B514000` 经公开 title ID 库核对为 **Super Mario Bros. Wonder / 超级马力欧兄弟 惊奇**（存档目录里也有 Yuna 的「超级马力欧兄弟 惊奇」）。
- export.json 里该条 `name` 是 273 个字符的二进制垃圾：含 **150 个 U+FFFD 替换符、24 个控制字符**（如 `* \u0001 …AJ…`），不是合法 UTF-8 标题名；在列表/JSON 里会显示为乱码或像"没记录上"。
- 其余字段完好：`firstPlayed 1786258778`（2026-08-09 14:59:38）、`lastPlayed 1786259122`（15:05:22）、`launches 1`、`playtime 344 s`，8 条事件完整成对（Launched/Gained/Login/Lost/Gained/Lost/Logout/Closed），是正常的一次游玩。
- 上游 `Application/source/nx/Title.cpp`：名字直接 `this->name_ = std::string(lang->name)`，取自 `nsGetApplicationControlData(Storage)` 的 NACP 语言条目，无长度/UTF-8/NUL 终止校验；该构建在取这个标题的 NACP 时得到脏串，而存档侧名称正常。属于**名字解析/编码缺陷**，不是活动没记。
- 魔改版的自定义导出器把无法解码的字节逐个写成 U+FFFD（`EF BF BD`）、控制字符转义为 `\u00XX`，所以 JSON 仍然合法；官方原版 `nlohmann::json::dump(4)` 遇到非法 UTF-8 会抛 `type_error.316`（即 issue #29 的导出崩溃）。也就是说魔改版把这个问题从"导出崩溃"降级成了"名字乱码但文件可用"。

## 6. 设备上的 NRO = 你的魔改版构建产物（已核实，订正此前"疑似重编译"的推断）

### 6.1 本地仓库与 GitHub

- 本地仓库：`D:\CodePackage\Persoanl\NX-Activity-Log`，工作树干净，HEAD = `custom/looma-build` @ `4701a9f`，与 `origin` 完全同步。`origin` = `https://github.com/kirigayakazima/NX-Activity-Log.git`（`zdm65477730/NX-Activity-Log` 的 fork），`upstream/master` = `06aaf60`（tag `v1.6.0`）。fork 的 `master` 只是上游 v1.6.0，没有自己的提交；改动全在两条自定义分支上。无 release，只有 CI artifact。
- 你的两条提交（均为 2026-11-28 晚间，作者 `kirigayakazima`）：
  - **`71c919a`（21:38:59）`Fix JSON export crash via streaming UTF-8-safe writer and stats safety`** — 分支 `fix/streaming-json-export`，同时也是 `custom/looma-build` 的父提交。改 3 个文件 +300/−98：
    - `Application/source/Application.ExportJob.cpp`（371 行改动，重写）：不再用 nlohmann 建 DOM 后 `dump(4)`，改为流式写 32 KiB 缓冲到 `/switch/NX-Activity-Log/export.json.tmp`，完成后 remove+rename 成 `export.json`（防写一半留下空/残文件）；`writeJsonString()` 逐字节校验 UTF-8（拒绝过长编码、代理区、越界码点），非法字节替换为 U+FFFD，控制字符转义为 `\u00XX`；两个统计做空指针保护并取 `max(stats->launches, stats2->launches)`、`max(stats->playtime, stats2->playtime)`（事件扫描值 vs 官方 PDM 值取大者）。这就是修复 issue #29「导出到 90–100% 崩溃并留下空 export.json」的改动。
    - `Application/source/nx/PlayData.cpp`（17 行改动）：`getPlayEvents()` 的 OutFocus 去重条件加 `j > 0` 防越界；`getStatisticsForUser()` 把 `PdmPlayStatistics tmp` 零初始化、保存 `Result rc`，只在 `R_SUCCEEDED(rc)` 时读取统计（IPC 失败不再用未初始化栈值）。
    - `Application/source/ui/screen/Settings.cpp`（10 行改动）：Export/Import 按钮里先 `progressValue = 0; job = Job::Export/Import;` 再 `showOverlay()`，并用带 `error_code` 的 `filesystem::exists`；修进度回调竞态。
  - **`4701a9f`（21:39:53）`Add GitHub Actions workflow to build custom NX-Activity-Log.nro`** — 分支 `custom/looma-build`（HEAD）。只新增 `.github/workflows/build-nro.yml`：`devkitpro/devkita64` 容器、clone 并安装最新 `switchbrew/libnx`、`actions/checkout@v4` 带子模块、`make`、校验并上传 artifact `NX-Activity-Log-nro`。触发条件为 push 到 `custom/looma-build` 或手动 `workflow_dispatch`。
- GitHub 上（`gh` 账号 `kirigayakazima`）：远端分支 `master`=`06aaf60`、`fix/streaming-json-export`=`71c919a`、`custom/looma-build`=`4701a9f`。唯一一次 Actions run [46150740018](https://github.com/kirigayakazima/NX-Activity-Log/actions/runs/46150740018)「Build Custom NRO」2026-11-28 13:40:02Z 启动、13:43:42Z 完成，**success**；产物 artifact id `15265857341`（4,829,712 B zip，`expired=False`）。

### 6.2 设备 NRO 与 CI 产物哈希

| 来源 | 大小 | SHA-256 |
|---|---|---|
| Switch 拉回 `pull/switch/NX-Activity-Log/NX-Activity-Log.nro` | 10,935,481 B | `43633776FC3117FC01CF439E7D47696534D2BAD95D10A35E4D32F7BA2D2D8225` |
| CI artifact 解包 `analysis/ci_artifact/extracted/NX-Activity-Log.nro` | 10,935,481 B | 同上，**逐字节一致** |
| 官方 v1.6.0 release 附件（对照） | 10,923,193 B | `C04A8474…99EEA4` |

结论：**Switch 上装的就是你 11-28 晚用 GitHub Actions 构建的魔改版**。本地克隆的工作树里没有 `build/` 或 `.nro` 产物（只有源码），成品只在 GitHub Actions artifact 里；我已下载到 `analysis/ci_artifact/`，另在 `custom-build/` 放了单文件副本。

### 6.3 export.json 也出自魔改版

- 坏名字写成 `\u0001` 等转义 + `EF BF BD`（U+FFFD）序列，正是自定义 `writeJsonString` 的指纹（nlohmann 会直接抛异常）。
- `summary.launches` 逐标题等于 `Account Login` 条数（合计 169）；Labyrinth of Refrain 事件流只有 2 个 `Launched`，摘要却是 4 —— 符合改后的 `max(事件扫描, 官方PDM)`（官方 `total_launches=4` 压过事件扫描的 2）；官方原版只取事件扫描值，这里只会是 2。
- 7 个标题 `playtime` 比事件配对值多 1–17 s，也是 `max()` 取到了官方 PDM 值的结果。
- 导出时间戳 2026-11-28 22:01:09 +08，晚于 CI 完成时间 21:43:42 +08 → 这份 `export.json` 就是装上魔改版之后导出的。

### 6.4 对"漏记"结论的影响

- 魔改版只解决导出崩溃/原子写入/统计取值稳健性，**没有改**标题枚举与会话归属规则（`utils/NX.cpp`、`PlayData::getPDSessions`、`readPlayDataFromPdm` 的 `log_policy` 过滤都没动）→ 第 3 节"无账号事件会话被丢弃"在魔改版里依然存在；上次修的是 issue #29 导出崩溃，不是漏记。
- 反而因为你的流式导出，才能拿到这份完整 `export.json`（官方原版遇到坏标题名大概率直接崩成空文件）。
- export.json 停更在 11-28 是手动导出机制所致，与版本无关。

## 7. 可执行的下一步

1. **先重新导出**：在 Switch 上打开 NX-Activity-Log → Settings → Import/Export → Export（现在装的就是你的魔改版，导出会走流式写入与原子替换，可在导出后检查 `/switch/NX-Activity-Log/` 是否残留 `export.json.tmp`），生成新的 `/switch/NX-Activity-Log/export.json`，再拉到工作区比对；11-28 18:20 到导出时刻之间的游玩只会出现在新文件里（前提是 PDM 仍在保留期内）。应用内 All Activity 顶部总时长/启动次数读的是主机官方统计（README 明说这部分不可由插件修正），可与导出的 `summary` 对照。
2. **针对结构性漏记**：对不弹用户选择的 forwarder/模拟器/移植（RetroArch、GBAStation、tico、DNF 等），魔改版也不包含；若要做，在 `fix/streaming-json-export` 基础上按上游 issue #27 的思路改：会话无任何 Account 事件时归入显示、用已加载的全局事件补 titleID 列表，而不是调隐藏名单。隐藏/时长修正配置当前均为空，无需动。
3. **Cult of the Lamb**：7-25 那两次异常退出缺少的收尾事件已不在 PDM 中，JSON 无法补回；现在是 `max(事件, 官方)` 口径，建议以新导出里的官方 `lastPlayed/firstPlayed` 与主机实际记录核对。
4. **乱码标题**：数据在，只是名字坏了；魔改版已让它不再导致导出崩溃（替换为 U+FFFD）。要根治得回到上游 `Title.cpp` 的 NACP 名称读取处做长度/NUL 终止/UTF-8 校验，不合法时回退到占位名。

## 8. 复核脚本

- `analysis/diagnose_activity_log.py`：快照元数据、事件总量、摘要对账、异常标题、乱码、时钟漂移。
- `analysis/check_summary_formula.py`：逐标题比较 summary 与各候选计算公式。
- `analysis/compare_installed_vs_export.py`、`analysis/saves_yuna_names.txt`：存档目录与导出的名称对照。


## 9. 后续修复（2026-12-20）

见 [FIX_NOTES.md](FIX_NOTES.md)：fork 已挪到 `D:\CodePackage\swtich\NX-Activity-Log`，提交 `4023bca` 实现无账号会话显示，CI run 50593651650 构建，新 NRO 已写回 Switch。
