# ExamClient 希冀考试客户端

|                      |          |
| -------------------- | -------- |
| [English](README.md) | **简体中文** |

> **ExamClient v7.9.9 去限制补丁**：针对 ExamClient 桌面客户端的极简、可逆兼容性补丁。  
> 去掉强制全屏、永久置顶/抢焦点、路由断网、系统代理劫持与进程查杀，保留考试/作业页面全部功能，并且**不改动操作系统与任何其他软件**。

**软件识别**：本客户端的中文名是 **希冀考试客户端**。网上叫 “ExamClient” 的软件很多，本项目仅针对 **v7.9.9** 版本、窗口标题为 `Exam Client`、启动对话框标题为 `希冀考试客户端` 的这款客户端（见下方[软件截图](#软件截图)）。其原版 `ExamClient.exe` 大小为 2,272,624 字节，SHA-256 为 `e9b59098122db65372863b2b724a6cc95ca3e83934ab5f988d7a4d5931663437`。

📄 **[详细项目介绍（原因 / 过程 / 方法 / 验证）→ docs/PROJECT_INTRODUCTION.zh-CN.md](docs/PROJECT_INTRODUCTION.zh-CN.md)** · [English](docs/PROJECT_INTRODUCTION.md)

---

## 一句话简介（GitHub About）

> 已打补丁的 ExamClient v7.9.9 客户端：移除强制全屏、永久置顶、抢焦点、路由断网、系统代理劫持与进程查杀，保留考试页面全部功能。下载、替换原 exe，即可使用。

---

## 软件截图

**1. 打开后的主界面** —— 客户端加载的考试/作业门户（希冀计算机课程平台）：

![ExamClient 主界面](docs/images/examclient-main.jpg)

**2. 刚打开时的启动对话框** —— 要求输入令牌或考试地址，并显示 `客户端版本：v7.9.9`：

<img src="docs/images/examclient-launch-dialog.png" width="300" alt="希冀考试客户端启动对话框：输入令牌或考试地址，v7.9.9">

**3. 软件图标** —— 标题栏 / 任务栏上的 “CG” 图标：

<img src="docs/images/examclient-icon.png" width="118" alt="希冀考试客户端 软件图标">

> 截图取自原版（未打补丁的）v7.9.9 客户端，仅用于帮助识别目标软件；软件、图标及页面内容的全部权利归其原权利人所有。

---

## 下载即用（不需要其他文件或额外操作）

补丁版可执行文件已经放在仓库里：**[`ExamClient.exe`](ExamClient.exe)**（2,262,745 字节，SHA-256 `8cba80193a1eb0c9b4df2e082edee2fcaca90b0314232849880993fa616f8e7c`）。

1. 完全退出原来的客户端（任务管理器确认 `ExamClient.exe` 和 `QtWebEngineProcess.exe` 都已结束）；
2. 备份安装目录里的原版 `ExamClient.exe`；
3. **下载本仓库的 [`ExamClient.exe`](ExamClient.exe)，直接覆盖原目录中的 `ExamClient.exe`**；`_internal/` 文件夹保持原样不要动；
4. 正常启动客户端即可。不需要管理员权限，也不会弹 UAC。

**不需要**复制其他脚本、**不需要**安装 Python、**不需要**改任何系统设置。补丁版 exe 在补丁层面是自包含的：它只依赖同版本客户端自带的原 `_internal/` 运行库目录。

**使用条件与核对**

- 你本机安装的必须是**同一 v7.9.9 构建**：原版 `ExamClient.exe` 应为 2,272,624 字节，SHA-256 为 `e9b59098122db65372863b2b724a6cc95ca3e83934ab5f988d7a4d5931663437`。如果对不上，**不要覆盖**，请用 `tools/build_patch.py` 针对你自己的原版 exe 重新生成（见[自行构建](#自行构建可选用于审计或其他构建)）。
- 该 exe 没有数字签名（修改后原 Authenticode 签名必然失效，已被移除），Windows 首次运行可能提示 SmartScreen“未知发布者”，选“仍要运行”即可。
- **回滚**：用备份的原 `ExamClient.exe` 覆盖回去，或重装客户端。

> 如果你不想直接使用预编译 exe，下面的 `src/` + `tools/` 可以完整复现这个补丁。

## 为什么会有这个补丁

ExamClient v7.9.9 是一个用 PyInstaller 打包（Python 3.12 + PyQt6/QtWebEngine）的在线考试门户桌面外壳。当网页通知它“进入考试/锁定”后，它会把考生电脑变成一台 Kiosk 终端，用到的机制包括：

1. **强制全屏 + 永远置顶 + 抢焦点**
   - 主窗口带 `WindowStaysOnTopHint`；
   - 每 200 ms 定时执行 `SetWindowPos(HWND_TOPMOST)` + `SetForegroundWindow` + `SetFocus`；
   - 全局 `SetWinEventHook(EVENT_SYSTEM_FOREGROUND)`：任何其他窗口切到前台就立即 `SW_MINIMIZE` 最小化；
   - 全局低级键盘钩子 `WH_KEYBOARD_LL`：吞掉 `Alt+Tab`，并响应 Win 键。
2. **让其他所有软件断网**
   - **路由黑洞**：把每条 `0.0.0.0/0` 默认路由用 `route change` 的下一跳改成**本机接口自身的 IP**，未命中白名单的流量全部无法投递；只给少数目标 IP 加 `/32` 放行路由；
   - **封 IPv6**：禁用物理网卡的 `ms_tcpip6` 绑定（旧系统改用防火墙封 `::/0`），防止程序走 IPv6 绕过；
   - **系统代理 + 本地白名单代理**：在 `127.0.0.1:18888` 起 HTTP(S) 过滤代理，并改写 WinINET 注册表与 WinHTTP（`netsh winhttp set proxy`）把系统代理指向它；
   - **进程守护**：每秒扫描进程，`terminate()` 黑名单里的应用（各类浏览器、聊天工具、办公软件、任务管理器，甚至安全软件进程）。
3. **副作用：ARP 误报**
   - 上述“默认路由下一跳指向本机”与切换 IPv6 绑定的操作会扰乱协议栈，导致本机网卡在局域网内发出突发的 ARP 广播；带 ARP 防护的终端安全软件很容易把这判断成“ARP 攻击”并不断告警。
   - 经核对，客户端**没有任何构造/伪造 ARP 包的代码**，这属于它自己造成的误报。

这些机制对于“把网页显示出来”并不是必需的，却会影响多任务、无障碍使用以及用户自己的安全软件。本项目在**客户端内部**移除这些行为：页面照常加载、桥接接口照常工作，但不再锁屏、不再动路由/代理/IPv6、不再杀进程。

## 项目介绍

> 更完整的版本（含根因对照表、方案取舍、实现与验证细节）见 **[docs/PROJECT_INTRODUCTION.zh-CN.md](docs/PROJECT_INTRODUCTION.zh-CN.md)**（中文）· **[docs/PROJECT_INTRODUCTION.md](docs/PROJECT_INTRODUCTION.md)**（English）；下面为摘要。

### 原因：问题出在哪

对打包后的可执行文件做静态分析（PyInstaller onedir，内嵌 PYZ，Python 3.12 字节码）可知，自定义模块为 `main`、`browser_window`、`bridge`、`config`、`network_guard`、`proxy_server`、`system_proxy`、`url_guard`、`process_guard`、`vm_detector`（另有 macOS 变体）。**远端考试网页通过 QWebChannel 桥接层驱动所有开关**（`enable_network_isolation`、`set_prevent_switch`、`set_process_guard_enabled` 等）。四类症状对应的具体实现：

| 现象               | 客户端内的根因                                                                                                                                                                                                   |
| ---------------- | --------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- |
| 强制全面屏、永远最顶层      | `setWindowFlags(...WindowStaysOnTopHint)`、`showFullScreen()`；`_ensure_focus`（200 ms 定时器）→ `SetWindowPos(HWND_TOPMOST)` / `SetForegroundWindow` / `SetFocus`                                               |
| 切不出去、Alt+Tab 失效  | `_install_focus_guard`（`SetWinEventHook(EVENT_SYSTEM_FOREGROUND)` + 对他窗 `ShowWindow(SW_MINIMIZE)`）；`_install_win_key_block`（`SetWindowsHookExW(WH_KEYBOARD_LL)` 吞 `Alt+Tab`）                              |
| 其他软件全断网          | `NetworkGuard.enable()`：`route change 0.0.0.0 mask 0.0.0.0 <本机IP>` 黑洞 + `/32` 白名单；`_disable_ipv6()` 禁用 `ms_tcpip6`；`SystemProxy` 改写 WinINET/WinHTTP；`ProxyServer` 按主机名白名单过滤；`ProcessGuard._scan()` 杀黑名单进程 |
| 第三方安全软件报“ARP 攻击” | 路由黑洞与 IPv6 绑定切换导致本机网卡 ARP 突发；客户端无任何 ARP 伪造代码                                                                                                                                                              |

### 解决过程

1. **只读解包与反汇编**：解析 PyInstaller CArchive，解压 `main` 脚本与 PYZ 归档，用 CPython 3.12 反序列化字节码，逐函数反汇编。原始代码的文档字符串很完整，模块职责一目了然。
2. **运行时交叉验证**：把客户端自带的诊断日志与外部观察到的窗口/网络状态对照，确认“断网隔离”生效时刻与客户端日志里的隔离记录一致，而 ARP 告警紧跟其后出现，从而定性为路由黑洞的副作用。
3. **选择侵入性最小的补丁点**：**不动 PYZ 里的模块**，只替换 CArchive 中的 `main` 脚本入口为一个极小的包装脚本（编译为 Python 3.12 字节码），它负责：
   - 保持与原入口一致的、PyQt6 导入前的环境默认值；
   - 以类方法级别的 monkeypatch 把 `browser_window`、`network_guard`、`process_guard`、`system_proxy` 中涉及霸屏/断网/杀进程/改代理的方法替换为空操作，同时**保留桥接 API 的名称、参数与返回/状态语义**（例如 `enable_network_isolation` 仍会报告“已启用”，网页端的状态查询与重试逻辑不会报错）；
   - 把原 `main` 模块里的两个辅助函数常量替换为桩函数：`_ensure_cet_exclusion`（原本会写 IFEO 注册表 / 调 `Set-ProcessMitigation` 关 CET）与 `_is_admin_win32`（原本强制 UAC 提权重启；补丁后已无任何特权操作，直接以当前用户令牌运行）；
   - 最后 `exec` **原封不动的原 `main` 代码对象**。
4. **重建归档**：重新压缩新的 `main` 条目，重算 TOC 的偏移/对齐/Cookie，清除修改后已失效的 Authenticode 签名目录与 PE 校验和。其余条目的压缩数据和 PE 头以外的结构保持原样（PYZ 字节不变）。
5. **验证**：先在冻结运行时里自检（确认每个目标方法都已被替换、`NetworkGuard` 不改路由也能报告 enabled）；再真实启动做冒烟测试，检查窗口样式/位置、其他程序的前台保持情况、外部联网、默认路由/代理注册表/WinHTTP/IPv6 绑定/安全软件进程均未改变。

### 方法选择与原因

- **只改客户端可执行文件，不动系统**：不写 hosts、不加防火墙规则、不改路由、不改注册表代理、不动安全软件白名单；天然可逆（保留原 exe 即可回滚），也不会波及其他应用。
- **只替换 `main` 入口、保留 PYZ 原样**：相对逐函数改十几个模块的字节码，差异最小、失败点最少；新入口包住原始入口，原有逻辑全部沿用。
- **类方法级 monkeypatch 而不是重写 UI**：Qt 窗口、工具栏、下载、页面注入等逻辑全部保持原版；只让侵入式方法失能。
- **保留状态接口语义**：网页端询问“隔离是否启用 / 霸屏状态”仍能得到预期答复，不会触发 JS 侧异常分支。
- **补丁后无需管理员权限**：所有需要特权的操作都已移除，入口的管理员检查直接返回真。
- **已排除的备选方案**：改系统路由/代理/安全软件设置（影响全局、有残留、不可移植）；关闭安全软件或相关服务（不可接受）；逐函数改 PYZ 字节码（差异大、脆弱）；外挂注入式加载器（需要额外文件，不能"单 exe 覆盖"）。

### 补丁具体改了什么

| 原行为                                                                | 补丁后                                                                                                                                                  |
| ------------------------------------------------------------------ | ---------------------------------------------------------------------------------------------------------------------------------------------------- |
| `WindowStaysOnTopHint` + `SetWindowPos(HWND_TOPMOST)` + 200 ms 抢焦点 | 构造完成后去掉置顶标志；`_set_topmost` / `_force_foreground` 变空操作；`_ensure_focus` 只保留工具栏刷新，窗口首次可见时做一次普通最大化                                                       |
| `showFullScreen()` 霸屏全屏                                            | `_do_fullscreen` 只做一次普通最大化，保留任务栏，且尊重用户之后手动还原/最小化                                                                                                     |
| WinEvent 钩子最小化其他窗口                                                 | `_install_focus_guard` 空操作，不再安装钩子                                                                                                                    |
| 低级键盘钩子吞 `Alt+Tab`                                                  | `_install_win_key_block` 空操作                                                                                                                         |
| 路由黑洞 / `/32` 路由 / 禁用 IPv6 绑定                                       | `NetworkGuard.enable/disable/_add_block_routes/_add_host_route/_cleanup_host_routes` 均为空实现；`enable` 只置状态位；`_disable_ipv6` 返回 `False`；动态 `/32` 路由添加关闭 |
| 改写系统代理（WinINET 注册表 + WinHTTP `netsh`）及崩溃恢复                         | `SystemProxy` 的 enable/write/restore/recover 全部空操作，绝不触碰用户已有代理                                                                                        |
| 进程守护每秒杀黑名单应用                                                       | `ProcessGuard._scan` 空操作，不终止任何进程                                                                                                                     |
| 启动写 IFEO / 关 CET                                                   | `_ensure_cet_exclusion` 直接返回 `False`                                                                                                                 |
| 非管理员时 UAC 提权重启                                                     | `_is_admin_win32` 直接返回 `True`，以当前非提权令牌运行                                                                                                             |

**保留不变**：考试/作业页面加载、QWebChannel 桥接口及其所有方法、下载自动保存到桌面、切屏码工具栏、UA 伪装、证书白名单放行、虚拟机/多屏检测、单实例互斥与 IPC、"重新进入"流程、诊断日志。

### 验证结果（针对 v7.9.9 构建实测）

- 真实启动成功加载考试门户页面（`loadFinished ok=True`）；
- 主窗口为**普通最大化**：`topmost=False`、`IsZoomed=1`，窗口矩形保留任务栏可见；
- 将其他程序置于前台并等待数秒：保持前台、未被最小化、不被抢焦点；
- 客户端运行期间：其他进程外部 HTTPS 请求仍返回 `200`；默认路由仍指向真实网关；`ProxyEnable`/`ProxyServer`/WinHTTP 设置与各网卡 IPv6 绑定均未改变；已安装的安全软件进程存活；
- 结束客户端后无残留进程，系统状态与运行前一致。

## 仓库结构

```
ExamClient/
├── ExamClient.exe                 # 预编译补丁版（v7.9.9，下载后覆盖原文件即用）
├── README.md                      # 英文 README
├── README.zh-CN.md                # 本文件
├── docs/
│   ├── images/
│   │   ├── examclient-main.jpg          # 截图：打开后的主界面
│   │   ├── examclient-launch-dialog.png # 截图：启动输入令牌对话框
│   │   └── examclient-icon.png          # 软件图标（CG）
│   ├── PROJECT_INTRODUCTION.md    # 项目介绍英文版（English）
│   └── PROJECT_INTRODUCTION.zh-CN.md   # 项目介绍详细版（原因 / 过程 / 方法 / 验证）
├── src/
│   └── examclient_patch_main.py   # 会被编译进补丁版 main 入口的包装脚本
├── tools/
│   ├── extract_archive.py         # 只读的 CArchive / PYZ 查看工具
│   └── build_patch.py             # 从原版 exe 重新构建补丁版
└── LICENSE                        # MIT（仅代码与文档；预编译 exe 除外）
```

仓库根目录包含**预编译的补丁版** `ExamClient.exe`（见[下载即用](#下载即用不需要其他文件或额外操作)）。本仓库不包含**原版**客户端文件，使用补丁需要你自己已拥有原版客户端。

## 自行构建（可选，用于审计或其他构建）

只有想复核/复现构建，或你的客户端不是 v7.9.9 构建时才需要这一步。  
环境要求：**CPython 3.12 x64**（仅标准库），以及对应版本的原版 `ExamClient.exe`（v7.9.9）；目标目录保留原版 `_internal/` 文件夹。

```bash
# 1.（可选）查看原始归档结构
python tools/extract_archive.py path/to/original/ExamClient.exe --dump-dir extracted/

# 2. 生成补丁版可执行文件
py -3.12 tools/build_patch.py \
    --original path/to/original/ExamClient.exe \
    --output dist/ExamClient.exe
```

使用 Python 3.12 的原因：替换的入口是字节码，必须与客户端自带的 `python312.dll` 匹配。`build_patch.py` 会解析原 exe、把 `src/examclient_patch_main.py` 与原始 `main` 代码对象一起编译、写回 `main` 条目、重算 TOC/Cookie，并去掉失效的数字签名；归档中其他内容保持原样。

## 应用自己构建的 exe

1. 完全退出客户端（确认 `ExamClient.exe` 及其 `QtWebEngineProcess.exe` 子进程都已结束）；
2. 备份原版 `ExamClient.exe`；
3. 用构建出的 `ExamClient.exe` 覆盖它——**只需要这一个 exe**，`_internal/` 保持该版本原样；
4. 正常启动客户端，无需管理员/UAC。

**版本核对**：本补丁针对 v7.9.9 构建，其原版 `ExamClient.exe` 大小为 2,272,624 字节，SHA-256 为 `e9b59098122db65372863b2b724a6cc95ca3e83934ab5f988d7a4d5931663437`。版本不同请用 `tools/build_patch.py` 对那一版的原 exe 重新构建。

**回滚**：把备份的原版 `ExamClient.exe` 覆盖回去。重新安装/升级客户端也会覆盖掉补丁。

## 常见问题

- **会影响考试页面吗？** 不会。页面、JS、QWebChannel 桥接口、下载等都照常工作，只移除了本地的霸屏/断网/杀进程限制。注意：移除类防作弊限制可能违反你所在学校/平台的考试规则，详见免责声明。
- **数字签名还在吗？** 不在。修改后的 exe 原签名必然失效，补丁已将其清除，首次运行可能遇到 SmartScreen“未知发布者”提示，选择“仍要运行”即可。
- **除了 `ExamClient.exe` 还要复制别的文件吗？** 不需要。只要那台电脑是同一 v7.9.9 构建，下载仓库里这一个 exe 覆盖原 `ExamClient.exe` 即可，不用带脚本、不用装 Python、不用改运行库或注册表。
- **仓库里直接放 exe 安全吗？** 预编译文件就是补丁后的启动器（不带 `_internal`、不是安装包）；可以按上面的 SHA-256 校验，或者用 `src/` + `tools/` 自己重新构建。
- **为什么不直接关安全软件/改系统设置？** 那是全局性的、会残留并影响其他应用的；本补丁只改客户端，可逆、可移植。

## 隐私说明

本仓库不包含任何可识别用户的信息：没有内网/公网 IP、MAC 地址、主机名、用户名、学校名称、考试 URL、个人文件路径或凭据。研究过程中发现的厂商侧敏感信息（例如硬编码的令牌签名密钥、证书错误放行逻辑等）**刻意不予公开**。验证结论均以脱敏、通用化方式描述。

## 免责声明

本项目仅用于对你合法持有的软件进行**互操作性、无障碍与安全研究**及个人学习。它移除的是客户端侧的限制，使用它可能违反你所在学校或考试平台的规则。参加任何考试/作业时，你应自行遵守相应规定与法律法规。作者不鼓励任何学术不端行为，亦不对误用或使用修改版客户端造成的任何后果承担责任。

## 许可证

[MIT](LICENSE) —— 仅适用于本仓库的代码与文档。预编译的 `ExamClient.exe` 是对第三方软件的修改副本，**不在 MIT 许可范围内**，仅为已拥有原版客户端的用户提供便利补丁；原软件的全部权利归其原权利人所有。
