# 项目介绍：ExamClient（去限制补丁）

> **简体中文** | [English](PROJECT_INTRODUCTION.md)
>
> 本文说明项目的起因、问题根因、分析与解决过程、技术方案的选择理由以及验证方式。文中不包含任何个人设备信息、网络地址、考试地址或账号相关的敏感信息。

## 1. 项目定位

**项目名 / 仓库名**：ExamClient
**副标题**：ExamClient v7.9.9 去限制补丁（ExamClient Patch）
**一句话简介**：已打补丁的 ExamClient v7.9.9 客户端：移除强制全屏、永久置顶、抢焦点、路由断网、系统代理劫持与进程查杀，保留考试页面全部功能。下载、替换原 exe，即可使用。

**目标软件**：ExamClient v7.9.9（中文名：**希冀考试客户端**）—— 使用 PyInstaller（onedir 模式）打包、运行在 Python 3.12 + PyQt6 / QtWebEngine 之上的在线考试门户桌面外壳。窗口标题为 `Exam Client`，启动对话框标题为 `希冀考试客户端`。

**交付形态**：只替换客户端安装目录下的 `ExamClient.exe`。仓库根目录直接提供预编译的补丁版 `ExamClient.exe`（基于 v7.9.9 原版生成），下载后覆盖原文件即可使用，不需要其他文件或操作；仓库同时提供补丁源码、构建脚本与文档，供审计或针对其他构建自行重新生成。仓库不包含原版客户端文件，使用者需自行拥有原版客户端。

---

## 2. 起因：为什么需要这个补丁

在正常使用该客户端参加在线考试/作业时，会出现以下相互关联的现象：

1. **强制全屏、永远置顶**：窗口一旦进入“考试锁定”就全屏覆盖任务栏，且其他窗口无法盖在它上面。
2. **切不出去**：`Alt+Tab` 失效；其他程序被切到前台后会立刻被最小化；焦点被不断抢回。
3. **断其他软件的网络**：除考试相关地址外，浏览器、聊天工具、网盘等全部无法联网；退出后才恢复。即使程序在后台也会发现 IPv6 不可用、系统代理被改写。
4. **安全软件报“ARP 攻击”**：使用过程中第三方终端安全软件的 ARP 防护反复弹窗并“拦截”，日志里被记为本机网卡自身的 MAC/IP。

这些行为对正常多任务、无障碍使用、以及用户自己的安全软件都造成明显干扰，且第 4 点是一个容易引起恐慌的误报。项目的目标是在**不影响考试/作业页面正常功能**的前提下，消除上述副作用。

---

## 3. 根因分析

### 3.1 样本结构

- 可执行文件为 PyInstaller onedir 布局：`ExamClient.exe` 尾部附加 CArchive（含 `main` 入口脚本、运行时钩子、PYZ 归档等），同目录 `_internal/` 存放 `python312.dll`、PyQt6/QtWebEngine 运行库、`base_library.zip` 等。
- 解包 PYZ 后得到 160 个模块，其中自定义业务模块为：
  `main`、`bridge`、`browser_window`、`config`、`network_guard`、`proxy_server`、`system_proxy`、`url_guard`、`process_guard`、`vm_detector`（以及对应 macOS 版本）。
- 架构上是“网页驱动 + 本地特权执行器”：考试页面通过 QWebChannel 暴露的 `bridge` 对象反向调用 Python。是否锁屏、是否断网、是否杀进程、URL 白名单、切屏码等开关全部由远端页面下发。

### 3.2 四类现象对应的实现

| 现象 | 代码位置与机制 |
|---|---|
| 强制全屏、置顶 | `browser_window.py`：`__init__` 设置 `Qt.WindowStaysOnTopHint`；`_do_fullscreen` 在“霸屏”状态调用 `showFullScreen()`；`_force_foreground` 用 ctypes 调 `SetWindowPos(hwnd, HWND_TOPMOST, …)`、`SetForegroundWindow`、`SetActiveWindow`、`SetFocus` |
| 每 200ms 抢焦点 | `_focus_timer` 每 200ms 触发 `_ensure_focus`：发现前台不是本进程且未最小化时，等待 1s 宽限期后 `showFullScreen()` + `_force_foreground()` |
| 最小化其他窗口 | `_install_focus_guard` 注册 `SetWinEventHook(EVENT_SYSTEM_FOREGROUND, WINEVENT_OUTOFCONTEXT)`；回调 `_foreground_changed` 对非本进程、非系统窗口（输入法/任务栏/开始菜单等有白名单）直接 `ShowWindow(hwnd, SW_MINIMIZE)` |
| 吞 `Alt+Tab` | `_install_win_key_block` 注册 `SetWindowsHookExW(WH_KEYBOARD_LL)`；回调里遇到 `VK_TAB` 且 `LLKHF_ALTDOWN` 置位就 `return 1` 吞掉按键；Win 键则立刻抢前台 |
| 路由断网（核心） | `network_guard.py`：`enable()` 解析目标 URL 与 NCSI 探测域名的 IPv4，保存所有默认路由；对白名单 IP 加 `/32` 主机路由（沿用原本下一跳）；**对每条默认路由执行 `route change 0.0.0.0 mask 0.0.0.0 <该接口自身IP> metric 1 if <ifindex>`**，让下一跳指向自己形成黑洞；默认路由仍保留以维持系统“有网”图标。任何一条失败会整体回滚 |
| 封 IPv6 | `_disable_ipv6()`：PowerShell 枚举承载 `::/0` 的物理网卡（过滤虚拟机/VPN 虚拟网卡），执行 `Disable-NetAdapterBinding -ComponentID ms_tcpip6`；旧系统用 `netsh advfirewall` 封 `::/0`。改动前先把网卡名存盘，退出/下次启动恢复 |
| 系统代理劫持 | `system_proxy.py`：改 `HKCU\…\Internet Settings` 的 `ProxyEnable/ProxyServer` 指向 `127.0.0.1:18888`，广播 `WM_SETTINGCHANGE`，后台 `netsh winhttp set proxy`；`proxy_server.py` 是本地 HTTP(S) 过滤代理，按 `url_guard` 的主机名 glob 白名单放行或返回 403；对系统连通性探测域名伪造 200，让系统认为网络正常 |
| 进程查杀 | `process_guard.py`：`QTimer` 每 1000ms 用 psutil 遍历进程，命中 61 项黑名单（浏览器、IM、办公、网盘、任务管理器、远程控制、AI 客户端、甚至安全软件进程）即 `terminate()`；仅在网页调用 `set_process_guard_enabled(true)` 后生效 |
| 其他系统改动 | 启动时 `_ensure_cet_exclusion` 会用 `Set-ProcessMitigation`（失败则写 `HKLM\…\Image File Execution Options\…\MitigationOptions`）禁用本程序的 CET 影子栈；非管理员时 `_is_admin_win32` 触发 UAC 重新拉起自己 |

### 3.3 ARP 告警为什么是“自伤”

- 通读全部自定义模块及字符串，**不存在** `SendARP`、ARP 原始套接字、WinDivert/WFP、ARP 表写入、抓包等任何构造或伪造 ARP 的代码。
- 客户端诊断日志显示：“隔离启用（路由黑洞）”记录出现后约数秒，系统日志里就出现第一条 ARP 告警；随后是禁用 IPv6 绑定；安全软件把本机网卡自己的 MAC/IP 记为“攻击方”。
- 结论：默认路由的下一跳被改成自身 IP 后，未命中白名单的后台程序仍不断尝试外连，协议栈在本地网段反复做邻居解析/重试；加上网卡 IPv6 绑定被禁用/恢复引起的链路层宣告，短时间内产生大量 ARP 广播，超过安全软件 ARP 防护的频率阈值（或触发其“源 IP/MAC 与本机网卡配置一致性”规则），于是被误判为“ARP 攻击”。这是一个由客户端自身行为引发的误报，而不是外部攻击，也不是客户端在伪造 ARP。

---

## 4. 解决过程

### 4.1 只读分析阶段

1. 解析 `ExamClient.exe` 尾部的 PyInstaller CArchive：定位 Cookie（`MEI\x0c\x0b\x0a\x0b\x0e`），读出 TOC、数据区起点、Python 版本（312）与运行库名。
2. 解压 `main` 脚本条目与 `PYZ.pyz`；在匹配版本（CPython 3.12）下 `marshal.loads` 每个模块的代码对象，逐函数 `dis` 反汇编，并结合文档字符串还原模块职责与调用关系。
3. 结合本机运行日志（`%TEMP%\ExamClient_fault.log`）与外部只读观察（路由表、注册表代理项、窗口样式、进程列表）交叉验证：确认页面在何时调用 `enable_network_isolation`、`set_prevent_switch`，以及它们对应的系统变化。
4. 确认 ARP 告警的因果关系（见 3.3），排除“客户端主动 ARP 攻击”的可能。

### 4.2 方案选择

| 方案 | 结论 |
|---|---|
| 改 Windows 路由/代理/防火墙/安全软件设置 | ✗ 全局生效、影响其他软件、退出可能残留、每台机器都要重配 |
| 关闭/卸载安全软件或相关服务 | ✗ 降低系统安全性，不可接受 |
| 逐函数修改 PYZ 里的多个模块字节码 | ✗ 改动面大、易破坏栈/行号/异常表、维护困难 |
| 外挂加载器/DLL 注入劫持 | ✗ 需要额外文件，无法做到“只覆盖一个 exe”，易被杀软拦截 |
| **只替换 `main` 入口脚本为包装层 + 类方法级 monkeypatch** | ✓ 改动最小、保留原入口代码对象、不碰 PYZ、不动系统、可逆、单文件部署 |

### 4.3 实现方法

1. 用 CPython 3.12 编译一个新入口脚本 `src/examclient_patch_main.py`，其结构为：
   - 保持原入口在 import PyQt6 之前的两个环境默认值（`QT_QUICK_BACKEND=software`、`LIBGL_ALWAYS_SOFTWARE=1`）；
   - `_zx_install_patch()`：在导入 `browser_window`、`network_guard`、`process_guard`、`system_proxy` 后对类方法赋值：
     - 窗口：包装 `__init__` 在原始构造后清除 `WindowStaysOnTopHint`；`_set_topmost` / `_force_foreground` / `_install_focus_guard` / `_install_win_key_block` / `_add_dynamic_route` 置空；`_ensure_focus` 仅刷新工具栏并在窗口首次可见时最大化一次；`_do_fullscreen` 改为一次性普通最大化；
     - 网络：`NetworkGuard.enable` 仅写入 `_diag` 并把 `_enabled` 置真（供网页状态查询返回“已启用”），`disable` 仅置假；`_add_block_routes` / `_remove_block_routes` / `_add_host_route` / `_delete_host_route` / `_cleanup_host_routes` 置空；`_disable_ipv6` 返回 `False`；
     - 代理：`SystemProxy` 的 `enable_ie`（返回 `False`）、`_write_proxy`、`enable_winhttp`、`_enable_winhttp`、`restore_ie`、`restore_winhttp`、`_restore_winhttp`、`restore`、`restore_if_ours`、`_force_disable`、`recover_from_crash` 全部置空；
     - 进程：`ProcessGuard._scan` 置空；
   - 同时保留一个自检分支（环境变量触发）：只做断言并把结果写到临时日志后退出，用于真实冻结环境验证；
   - 末尾用占位常量 `exec` 原始 `main` 代码对象（构建时替换为真实代码对象）。
2. 构建脚本 `tools/build_patch.py`：
   - 直接从原版 exe 的 `main` 条目解出原始代码对象；
   - 把其中 `_ensure_cet_exclusion`、`_is_admin_win32` 两个函数常量替换为桩函数（分别返回 `False`、`True`）；
   - 编译包装脚本并把占位常量替换为打过桩的原始 `main` 代码对象，`marshal.dumps` 得到新的 `main` 条目；
   - 重建 CArchive：重新压缩新 `main`、其余条目按原样重建、TOC 每条按 16 字节对齐并重算偏移、重新生成 Cookie；
   - 在 PE 头中把安全目录（Certificate Table）清零、校验和清零，并丢弃原文件尾部已失效的 Authenticode 签名，得到干净的无签名 exe。
3. 部署：原版 exe 备份后，用生成的文件覆盖。目标机只需这一个 exe（`_internal` 保持原版本文件）。

---

## 5. 验证方法与结果

### 5.1 冻结运行时自检

在真实 exe 进程中（环境变量触发、执行到原入口前退出）导入真实模块，逐项断言：
- 所有目标类方法已指向补丁函数（如 `ensure_focus=_patched_ensure_focus`、`force_foreground=_noop` 等）；
- `NetworkGuard().enable([...])` 后 `enabled=True`、`diag.status='enabled'`，`disable()` 后 `enabled=False`，全程不执行任何外部命令；
- 自检退出码 0，无窗口、无 UAC、无系统改动。

### 5.2 真实启动冒烟测试

在测试机上以普通用户启动补丁版并加载考试门户页面，观察结果：
- 页面加载成功（`loadFinished ok=True`），QWebChannel 桥接正常初始化；
- 主窗口为普通最大化窗口：扩展样式不含 `WS_EX_TOPMOST`，`IsZoomed=1`，窗口矩形保留任务栏空间；
- 将另一程序置于前台并等待数秒：仍保持前台、未被最小化、未被抢焦点；
- 客户端运行期间：其他进程的外部 HTTPS 请求返回 200；默认路由仍指向真实网关；`ProxyEnable=0` 且 `ProxyServer` 未被改写（保持用户自己的本地代理设置）；WinHTTP 仍为直连；所有网卡 `ms_tcpip6` 绑定均为启用；安全软件进程正常存活；
- 终止客户端后无残留进程，系统状态与启动前一致。

### 5.3 构建一致性

- 用 `tools/build_patch.py` 对同一原版 exe 重复构建，产物结构、大小和所有条目一致；反序列化后的 `main` 代码对象与已部署版本逐字段一致（两次构建的 exe 仅因 marshal 序列化细节不同而在哈希上有差异，行为相同）。

---

## 6. 局限性与注意事项

- **仅适配 v7.9.9 构建**：不同版本请用各自的原版 exe 重新执行构建脚本；新版本若改动模块/方法名，需要同步更新包装脚本。
- **数字签名**：修改必然使原签名失效，产物为无签名 exe，可能触发 SmartScreen 提示。
- **客户端更新/重装**：会覆盖补丁，需要重新构建替换。
- **页面侧逻辑**：补丁保留所有桥接口与状态语义，但若未来页面依赖新的客户端行为（如真实探测本机是否被隔离），补丁不会伪造该探测结果；目前验证下不影响页面使用。
- **合规性**：补丁移除的是客户端侧的防作弊类限制。使用者应自行确认所在学校/考试平台的规定，仅将其用于允许的场景（如个人学习、兼容性/无障碍需求）。

---

## 7. 隐私与负责任披露

- 仓库与文档不包含任何个人设备信息：无内网/公网 IP、MAC、主机名、用户名、学校名、考试 URL、个人目录路径或账号凭据；截图、日志原文均未收录。
- 分析中发现的厂商侧敏感问题（客户端内硬编码的 JWT 签名密钥、对白名单主机静默接受无效 TLS 证书、UA 伪装等）**只做概括性说明，不公开具体值或利用方式**，避免被滥用。建议相关厂商修复：移除硬编码密钥、严格校验证书、将反作弊能力放到服务端。
- 仓库仅托管**补丁后**的 `ExamClient.exe`，不托管原版客户端；如需针对其他构建生成补丁，请用自己的原版 exe 运行 `tools/build_patch.py`。

## 8. 许可证

MIT（见仓库根目录 `LICENSE`）。仅覆盖本仓库的源代码与文档。预编译的 `ExamClient.exe` 是对第三方软件的修改副本，不在 MIT 许可范围内，仅为已拥有原版客户端的用户提供便利补丁，原软件的全部权利归其原权利人所有。
