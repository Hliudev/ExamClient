# Project Introduction: ExamClient (De-Restriction Patch)

> **English** | [简体中文](PROJECT_INTRODUCTION.zh-CN.md)
>
> This document explains why the project exists, the root causes of the problems, how they were analysed and solved, why the technical approach was chosen, and how the result was verified. It contains no personal device information, network addresses, exam URLs or account-related sensitive data.

## 1. Project positioning

**Project / repository name**: ExamClient
**Subtitle**: ExamClient v7.9.9 de-restriction patch (ExamClient Patch)
**One-line summary**: Patched ExamClient v7.9.9 client: removes forced fullscreen, always-on-top, focus stealing, route-blackhole network cut, system-proxy hijacking and process killing, while keeping the exam portal fully functional. Download, replace the original exe, done.

**Target software**: ExamClient v7.9.9 (Chinese name: **希冀考试客户端**, *Xiji Exam Client*) — a desktop wrapper for an online exam portal, packaged with PyInstaller (onedir mode) and running on Python 3.12 + PyQt6 / QtWebEngine. The window title is `Exam Client` and the startup dialog is titled `希冀考试客户端` (see screenshots in the READMEs).

**Distribution**: only `ExamClient.exe` inside the client's installation directory is replaced. The repository root ships a prebuilt patched `ExamClient.exe` (generated from the v7.9.9 original): download it and overwrite the original file — no other files or steps are required. The repository also includes the patch source, build scripts and documentation for auditing or for rebuilding against other builds. The original vendor executable is not included; users must own the original client.

---

## 2. Motivation: why this patch is needed

When using the client normally for online exams/assignments, the following interrelated symptoms appear:

1. **Forced fullscreen, always on top**: once the window enters "exam lock" it covers the whole screen including the taskbar, and other windows cannot be placed above it.
2. **Cannot switch away**: `Alt+Tab` stops working; any other application brought to the foreground is immediately minimized; focus is repeatedly pulled back.
3. **Other applications lose network access**: except for exam-related addresses, browsers, chat tools, cloud drives, etc. cannot reach the internet; everything recovers only after exiting. Even in the background, one finds IPv6 unavailable and the system proxy rewritten.
4. **Security software reports an "ARP attack"**: during use, a third-party endpoint security product's ARP protection repeatedly pops up and "blocks" traffic, logging the machine's own NIC MAC/IP as the attacker.

These behaviours significantly interfere with normal multitasking, accessibility, and the user's own security software; item 4 in particular is a worrying false positive. The project aims to remove these side effects **without affecting the normal functionality of the exam/homework portal**.

---

## 3. Root-cause analysis

### 3.1 Sample structure

- The executable is a PyInstaller onedir build: `ExamClient.exe` has a CArchive appended at its tail (containing the `main` entry script, runtime hooks, the PYZ archive, etc.), and the sibling `_internal/` directory holds `python312.dll`, PyQt6/QtWebEngine runtime libraries, `base_library.zip`, and so on.
- Unpacking the PYZ yields 160 modules. The custom business modules are:
  `main`, `bridge`, `browser_window`, `config`, `network_guard`, `proxy_server`, `system_proxy`, `url_guard`, `process_guard`, `vm_detector` (plus macOS variants).
- Architecturally it is a "web-page-driven local privileged executor": the exam page calls back into Python through the `bridge` object exposed over QWebChannel. Every switch — locking the screen, cutting the network, killing processes, URL allowlists, switch codes — is instructed by the remote page.

### 3.2 Implementation behind the four symptom groups

| Symptom | Code location and mechanism |
|---|---|
| Forced fullscreen / always on top | `browser_window.py`: `__init__` sets `Qt.WindowStaysOnTopHint`; `_do_fullscreen` calls `showFullScreen()` in "lock" state; `_force_foreground` uses ctypes to call `SetWindowPos(hwnd, HWND_TOPMOST, …)`, `SetForegroundWindow`, `SetActiveWindow`, `SetFocus` |
| Focus stolen every 200 ms | `_focus_timer` fires `_ensure_focus` every 200 ms: if the foreground window is not this process and it is not minimized, after a 1 s grace period it calls `showFullScreen()` + `_force_foreground()` |
| Minimizing other windows | `_install_focus_guard` registers `SetWinEventHook(EVENT_SYSTEM_FOREGROUND, WINEVENT_OUTOFCONTEXT)`; callback `_foreground_changed` directly calls `ShowWindow(hwnd, SW_MINIMIZE)` on any non-own, non-system window (IME, taskbar, Start menu etc. are allowlisted) |
| Swallowing `Alt+Tab` | `_install_win_key_block` registers `SetWindowsHookExW(WH_KEYBOARD_LL)`; in the callback, `VK_TAB` with the `LLKHF_ALTDOWN` flag returns 1 to swallow the key; the Windows key immediately forces the client to the foreground |
| Network cut via routing (core) | `network_guard.py`: `enable()` resolves IPv4 addresses of target URLs and NCSI probe hosts, saves every default route; adds `/32` host routes for allowlisted IPs (reusing their original next hop); **for every default route executes `route change 0.0.0.0 mask 0.0.0.0 <own interface IP> metric 1 if <ifindex>`**, making the next hop point to itself to form a black hole; the default route is kept so the system still shows a "connected" icon. Any failure triggers a full rollback |
| Blocking IPv6 | `_disable_ipv6()`: via PowerShell, enumerates physical adapters carrying `::/0` (filtering out VM/VPN virtual adapters) and runs `Disable-NetAdapterBinding -ComponentID ms_tcpip6`; older systems use `netsh advfirewall` to block `::/0`. Adapter names are persisted before changes and restored on exit/next start |
| System proxy hijack | `system_proxy.py`: writes `ProxyEnable/ProxyServer` under `HKCU\…\Internet Settings` to point at `127.0.0.1:18888`, broadcasts `WM_SETTINGCHANGE`, and runs `netsh winhttp set proxy` in the background; `proxy_server.py` is a local HTTP(S) filtering proxy that allows or 403-blocks by `url_guard` hostname glob allowlist, and fakes HTTP 200 for system connectivity-probe hosts so the OS believes the network is fine |
| Process killing | `process_guard.py`: a `QTimer` walks processes with psutil every 1000 ms and `terminate()`s any hit on a 61-entry blacklist (browsers, IM, office suites, cloud drives, task manager, remote-control tools, AI clients, and even security software); active only after the page calls `set_process_guard_enabled(true)` |
| Other system changes | On startup `_ensure_cet_exclusion` uses `Set-ProcessMitigation` (or writes `HKLM\…\Image File Execution Options\…\MitigationOptions` on failure) to disable CET shadow stack for itself; `_is_admin_win32` triggers a UAC re-launch when not elevated |

### 3.3 Why the ARP alert is self-inflicted

- Reading every custom module and string shows **no** ARP construction or forgery code whatsoever: no `SendARP`, no raw ARP sockets, no WinDivert/WFP, no ARP table writes, no packet capture.
- The client's own diagnostic log shows: a few seconds after the "isolation enabled (route blackhole)" record appears, the first ARP alert appears; then IPv6 binding is disabled; the security product records the machine's own NIC MAC/IP as the "attacker".
- Conclusion: once the default route's next hop is changed to the host's own IP, background programs not on the allowlist keep attempting outbound connections, so the protocol stack repeatedly performs neighbour resolution/retries on the local segment. Combined with link-layer announcements caused by disabling/restoring the IPv6 binding, a burst of ARP broadcasts is produced within a short time. This exceeds the ARP protection frequency threshold (or trips its "source IP/MAC must match local NIC configuration" rule), and is therefore misclassified as an "ARP attack". It is a false positive caused by the client's own behaviour — not an external attack, and not the client forging ARP.

---

## 4. Solution process

### 4.1 Read-only analysis phase

1. Parse the PyInstaller CArchive at the tail of `ExamClient.exe`: locate the cookie (`MEI\x0c\x0b\x0a\x0b\x0e`), read the TOC, data-section base, Python version (312) and runtime library name.
2. Decompress the `main` script entry and `PYZ.pyz`; under the matching runtime (CPython 3.12), `marshal.loads` each module's code object, disassemble every function with `dis`, and reconstruct module responsibilities and call relationships aided by docstrings.
3. Cross-check the client's own runtime log (`%TEMP%\ExamClient_fault.log`) against external read-only observations (route table, proxy registry entries, window styles, process list): confirm when the page calls `enable_network_isolation` and `set_prevent_switch`, and the exact system changes that follow.
4. Confirm the causal relationship of the ARP alerts (see 3.3), ruling out any "client-initiated ARP attack".

### 4.2 Design choice

| Option | Verdict |
|---|---|
| Modify Windows routes/proxy/firewall/security-software settings | ✗ Global effects, impacts other apps, may leave residue after exit, must be reconfigured on every machine |
| Disable/uninstall security software or related services | ✗ Reduces system security; unacceptable |
| Byte-patch many modules inside the PYZ one function at a time | ✗ Large diff, easy to corrupt stack/line tables/exception tables, hard to maintain |
| External loader / DLL injection | ✗ Requires extra files, cannot be "replace one exe"; often flagged by AV |
| **Replace only the `main` entry script with a wrapper + class-level monkeypatching** | ✓ Smallest diff, keeps the original entry code object, leaves PYZ untouched, no system changes, reversible, single-file deployment |

### 4.3 Implementation

1. Compile a new entry script `src/examclient_patch_main.py` with CPython 3.12. Its structure:
   - Preserve the two environment defaults the original entry sets before importing PyQt6 (`QT_QUICK_BACKEND=software`, `LIBGL_ALWAYS_SOFTWARE=1`);
   - `_zx_install_patch()`: after importing `browser_window`, `network_guard`, `process_guard`, `system_proxy`, assign class methods:
     - Window: wrap `__init__` to clear `WindowStaysOnTopHint` after original construction; `_set_topmost` / `_force_foreground` / `_install_focus_guard` / `_install_win_key_block` / `_add_dynamic_route` become no-ops; `_ensure_focus` only refreshes the toolbar and maximizes once when the window first becomes visible; `_do_fullscreen` becomes a one-time normal maximize;
     - Network: `NetworkGuard.enable` only writes `_diag` and sets `_enabled = True` (so the page's status queries still read "enabled"), `disable` only sets it False; `_add_block_routes` / `_remove_block_routes` / `_add_host_route` / `_delete_host_route` / `_cleanup_host_routes` become no-ops; `_disable_ipv6` returns `False`;
     - Proxy: `SystemProxy`'s `enable_ie` (returns `False`), `_write_proxy`, `enable_winhttp`, `_enable_winhttp`, `restore_ie`, `restore_winhttp`, `_restore_winhttp`, `restore`, `restore_if_ours`, `_force_disable`, `recover_from_crash` all become no-ops;
     - Process: `ProcessGuard._scan` becomes a no-op;
   - Keep a self-test branch (env-var triggered): only performs assertions, writes results to a temp log and exits — used for verification inside the real frozen runtime;
   - At the end, `exec` the original `main` code object via a placeholder constant (replaced with the real code object during the build).
2. Build script `tools/build_patch.py`:
   - Extract the original code object directly from the original exe's `main` entry;
   - Replace the `_ensure_cet_exclusion` and `_is_admin_win32` function constants with stubs (returning `False` and `True` respectively);
   - Compile the wrapper, substitute the placeholder with the stubbed original `main` code object, and `marshal.dumps` the new `main` entry;
   - Rebuild the CArchive: recompress the new `main`, rebuild the other entries unchanged, align each TOC record to 16 bytes with recomputed offsets, regenerate the cookie;
   - In the PE header, zero the security directory (Certificate Table) and checksum, and drop the stale Authenticode signature from the file tail — producing a clean unsigned exe.
3. Deployment: back up the original exe and overwrite it with the generated file. The target machine only needs this one exe (its `_internal/` stays from the same client build).

---

## 5. Verification and results

### 5.1 Frozen-runtime self-test

Inside the real exe process (triggered by an environment variable; exits before the original entry runs), import the real modules and assert:
- Every target class method points at the patched function (e.g. `ensure_focus=_patched_ensure_focus`, `force_foreground=_noop`, etc.);
- After `NetworkGuard().enable([...])`: `enabled=True` and `diag.status='enabled'`; after `disable()`: `enabled=False`; no external command is executed throughout;
- Self-test exits with code 0, no window, no UAC, no system changes.

### 5.2 Real-launch smoke test

Launch the patched build as a normal user on a test machine, load the exam portal page, and observe:
- The page loads successfully (`loadFinished ok=True`); QWebChannel bridge initializes normally;
- The main window is a normal maximized window: extended style lacks `WS_EX_TOPMOST`, `IsZoomed=1`, window rectangle leaves taskbar space visible;
- Bring another program to the foreground and wait several seconds: it stays in the foreground, is not minimized, and focus is not stolen;
- While the client runs: external HTTPS requests from other processes return 200; the default route still points to the real gateway; `ProxyEnable=0` and `ProxyServer` is not rewritten (the user's own local proxy setting is preserved); WinHTTP remains direct; every adapter's `ms_tcpip6` binding stays enabled; the security software process stays alive;
- After terminating the client: no leftover processes; system state identical to before launch.

### 5.3 Build reproducibility

- Rebuilding from the same original exe with `tools/build_patch.py` repeats the same layout, sizes and entries; the deserialized `main` code object is field-for-field identical to the deployed build (the two exe files differ in hash only because of marshal serialization details; behaviour is identical).

---

## 6. Limitations and notes

- **Only for the v7.9.9 build**: for other versions run the build script against that version's original exe; if a new version renames modules or methods, update the wrapper accordingly.
- **Digital signature**: any modification invalidates the original signature; the result is unsigned and may trigger a SmartScreen prompt.
- **Client updates / reinstall**: overwrite the patch; rebuild and replace again.
- **Page-side logic**: the patch keeps all bridge interfaces and their state semantics, but if a future page relies on new client behaviour (e.g. actively verifying whether the machine is isolated), the patch will not fake that probe; under current verification this does not affect page use.
- **Compliance**: the patch removes client-side, anti-cheat-like restrictions. Users must confirm and follow their institution's / exam platform's rules themselves, and use it only in permitted scenarios (e.g. personal study, compatibility/accessibility needs).

---

## 7. Privacy and responsible disclosure

- The repository and documents contain no personal device information: no private/public IP addresses, MAC addresses, hostnames, usernames, school names, exam URLs, personal directory paths or account credentials; screenshots and raw logs are not included.
- Vendor-side issues found during analysis (e.g. a hard-coded JWT signing key in the client, silently accepting invalid TLS certificates for allowlisted hosts, UA spoofing) are **described only in general terms**; concrete values and exploitation methods are deliberately not published. Vendors are advised to fix them: remove hard-coded keys, verify certificates strictly, and move anti-cheat capabilities server-side.
- The repository hosts only the **patched** `ExamClient.exe`, not the original client; to patch other builds, run `tools/build_patch.py` against your own original exe.

## 8. License

MIT (see `LICENSE` at repository root). It covers only the source code and documentation of this repository. The prebuilt `ExamClient.exe` is a modified copy of third-party software and is not covered by the MIT license; it is provided only as a convenience patch for owners of the original client, and all rights in the original software remain with its respective rights holder.
