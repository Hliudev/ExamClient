# ExamClient 希冀考试客户端

**English** | [简体中文](README.zh-CN.md)

> **ExamClient v7.9.9 patch** — a minimal, reversible compatibility patch for the ExamClient desktop launcher.
> It removes forced fullscreen, always-on-top focus hijacking, network blackholing, system-proxy hijacking and process killing — while keeping the exam/homework portal fully functional and leaving the operating system untouched.

**Software identification**: the Chinese name of this client is **希冀考试客户端** (*Xiji Exam Client*). Many unrelated apps share the generic name "ExamClient" — this project targets specifically the **v7.9.9** desktop client whose window title is `Exam Client` and whose startup dialog is titled `希冀考试客户端` (see [Screenshots](#screenshots) below). Its original `ExamClient.exe` is 2,272,624 bytes / SHA-256 `e9b59098122db65372863b2b724a6cc95ca3e83934ab5f988d7a4d5931663437`.

[![Platform](https://img.shields.io/badge/platform-Windows%2010%2F11%20x64-lightgrey)](#)
[![Python](https://img.shields.io/badge/bytecode-Python%203.12-blue)](#)
[![Target](https://img.shields.io/badge/target-ExamClient%20v7.9.9-informational)](#)
[![License](https://img.shields.io/badge/license-MIT-green)](LICENSE)

📄 **[Detailed project introduction → docs/PROJECT_INTRODUCTION.md](docs/PROJECT_INTRODUCTION.md)** · [简体中文](docs/PROJECT_INTRODUCTION.zh-CN.md)

---

## Short description (GitHub "About")

> Patched ExamClient v7.9.9 launcher: removes forced fullscreen, always-on-top focus lock, network blackholing, system-proxy hijack and process killing while keeping the exam portal fully functional. Download, replace the original exe, done.

---

## Screenshots

**1. Main window after launch** — the client wraps the exam/assignment portal (希冀 computer courses platform):

![ExamClient main window](docs/images/examclient-main.jpg)

**2. Startup dialog** — on first launch it asks for a token or exam address and shows `客户端版本：v7.9.9`:

<img src="docs/images/examclient-launch-dialog.png" width="300" alt="ExamClient startup dialog: token / exam address input, v7.9.9">

**3. Application icon** — the "CG" logo shown in the title bar and taskbar:

<img src="docs/images/examclient-icon.png" width="118" alt="ExamClient application icon">

> Screenshots are taken from the original, unpatched v7.9.9 client and are included only to identify the target software. All rights in the application, its logo and page content belong to their respective owners.

---

## Download & use (no other files or steps needed)

The prebuilt patched executable is included in this repository: **[`ExamClient.exe`](ExamClient.exe)** (2,262,745 bytes, SHA-256 `8cba80193a1eb0c9b4df2e082edee2fcaca90b0314232849880993fa616f8e7c`).

1. **Close** the original ExamClient completely (`ExamClient.exe` and its `QtWebEngineProcess.exe` child processes).
2. **Back up** the original `ExamClient.exe` in your installation folder.
3. **Download [`ExamClient.exe`](ExamClient.exe) from this repo and overwrite your original `ExamClient.exe`** with it. Keep the existing `_internal/` folder untouched.
4. Start the client normally. No administrator/UAC prompt is needed.

That is all — you do **not** need to copy any script, install Python, or change any system setting. The patched exe is self-contained with respect to the patch (it loads the original `_internal/` runtime folder that ships with the same client build).

**Requirements / checks**

- Your installed client must be the **same v7.9.9 build**. Its original `ExamClient.exe` should be 2,272,624 bytes (SHA-256 `e9b59098122db65372863b2b724a6cc95ca3e83934ab5f988d7a4d5931663437`). If it differs, do **not** overwrite it — rebuild with `tools/build_patch.py` against your own exe (see [Building the patch yourself](#building-the-patch-yourself)).
- The file is unsigned (the original Authenticode signature becomes invalid after patching, so it is stripped). Windows SmartScreen may show "unknown publisher" once — choose "Run anyway".
- **Rollback**: overwrite `ExamClient.exe` with your backup, or reinstall the client.

> If you prefer not to trust a prebuilt binary, every byte of the patch is reproducible from `src/` + `tools/` using the instructions below.

## Why this patch exists

ExamClient v7.9.9 is a PyInstaller-packaged, PyQt6/QtWebEngine-based desktop wrapper for an online exam portal. Once a page instructs it to "lock down", it turns the candidate's PC into a kiosk by combining several aggressive mechanisms:

1. **Forced fullscreen + always-on-top + focus hijacking**
   - `WindowStaysOnTopHint` on the main window;
   - a 200 ms timer calling `SetWindowPos(HWND_TOPMOST)` + `SetForegroundWindow` + `SetFocus`;
   - a global `SetWinEventHook(EVENT_SYSTEM_FOREGROUND)` that immediately minimizes *any other* foreground window;
   - a global low-level keyboard hook (`WH_KEYBOARD_LL`) that swallows `Alt+Tab` (and reacts to the Windows key).
2. **Network lock-down for every other program**
   - a route-table **blackhole**: every `0.0.0.0/0` default route is rewritten with `route change ... <own interface IP>`, so everything outside the allowlist becomes undeliverable; only a handful of `/32` allowlisted IPs keep working;
   - IPv6 is blocked by disabling the `ms_tcpip6` binding on physical adapters (or an outbound firewall rule on older systems);
   - a local HTTP(S) filtering proxy on `127.0.0.1:18888` with a hostname allowlist, and the **system proxy** (WinINET registry + WinHTTP via `netsh`) is pointed at it;
   - a background process guard that terminates blacklisted applications every second (browsers, chat tools, office suites, task manager, and even security software).
3. **Collateral damage**
   - Because the blackhole route and IPv6 binding toggles disturb the protocol stack, the machine emits bursts of ARP traffic from its own NIC. Third-party endpoint security suites with ARP protection can misinterpret this as an "ARP attack" and spam alerts — even though the client contains **no ARP packet crafting code at all**. It is a self-inflicted false positive.
   - Killing security tools, blocking all other network access and locking the desktop make the client hostile to normal multi-tasking, accessibility tools, and the user's own security software.

None of this is necessary to display an exam page. The goal of this project is to keep the wrapper working (page loading, bridge APIs, downloads, single-instance/IPC, etc.) while removing the kiosk/network/process side effects **inside the client itself**, with no changes to Windows settings, routes, proxies, registry, or antivirus configuration.

## Project introduction

> Full write-up (root-cause table, design trade-offs and verification): **[docs/PROJECT_INTRODUCTION.md](docs/PROJECT_INTRODUCTION.md)** (English) · **[docs/PROJECT_INTRODUCTION.zh-CN.md](docs/PROJECT_INTRODUCTION.zh-CN.md)** (中文). The summary below is the English version.

### Cause — what the client actually does

Static analysis of the packed executable (PyInstaller one-dir, Python 3.12 bytecode) shows the custom modules are `main`, `browser_window`, `bridge`, `config`, `network_guard`, `proxy_server`, `system_proxy`, `url_guard`, `process_guard`, `vm_detector` (plus macOS variants). The remote exam page drives everything through a QWebChannel bridge (`enable_network_isolation`, `set_prevent_switch`, `set_process_guard_enabled`, ...). The four symptoms map to concrete code:

| Symptom | Root cause in the client |
|---|---|
| Forced fullscreen / always on top | `setWindowFlags(...WindowStaysOnTopHint)`, `showFullScreen()`, `_ensure_focus` (200 ms timer) → `SetWindowPos(HWND_TOPMOST)` / `SetForegroundWindow` / `SetFocus` |
| Focus can't leave the client / Alt+Tab broken | `_install_focus_guard` (`SetWinEventHook(EVENT_SYSTEM_FOREGROUND)`, `ShowWindow(SW_MINIMIZE)` on other windows) and `_install_win_key_block` (`SetWindowsHookExW(WH_KEYBOARD_LL)` swallowing `Alt+Tab`) |
| Other apps lose network | `NetworkGuard.enable()`: `route change 0.0.0.0 mask 0.0.0.0 <own-IP>` blackhole + `/32` whitelist; `_disable_ipv6()` disables `ms_tcpip6`; `SystemProxy` hijacks WinINET/WinHTTP; `ProxyServer` filters by hostname; `ProcessGuard._scan()` kills blacklisted processes |
| Third-party AV reports "ARP attack" | Side effect of the blackhole route and IPv6 toggle causing ARP bursts from the machine's own adapter; no ARP forging code exists in the client |

### Solution process

1. **Unpack & inspect (read-only)**: parse the PyInstaller CArchive, decompress the `main` script and the PYZ archive, unmarshal with CPython 3.12, and dump per-function disassembly. Docstrings and structured code made the behavior of every module clear.
2. **Confirm at runtime**: correlate the client's own diagnostic log with observed window/network state to verify, e.g., that the route blackhole is enabled at the same moment the "lockdown" begins and that the ARP alerts follow immediately after.
3. **Choose the least invasive patch point**: the PYZ modules are untouched. Only the `main` script entry in the CArchive is replaced with a tiny wrapper (compiled to Python 3.12 bytecode) that:
   - keeps the same pre-Qt environment defaults as the original entry;
   - monkeypatches the relevant class methods in `browser_window`, `network_guard`, `process_guard` and `system_proxy` so the kiosk/network/process actions become no-ops, while **keeping the public bridge API and its return values/state flags intact** (e.g., `enable_network_isolation` still reports "enabled" so the web page's status queries keep working);
   - substitutes two helper functions inside the original `main` module (`_ensure_cet_exclusion`, which writes an IFEO registry key, and `_is_admin_win32`, which forces a UAC re-launch that is no longer needed);
   - then `exec`s the **original** `main` module code object unchanged.
4. **Rebuild the archive**: recompress the replacement `main` entry, recompute TOC offsets/alignment/cookie, strip the now-invalid Authenticode signature directory and stale PE checksum. All other archive entries (PYZ, runtime hooks, metadata) stay byte-identical.
5. **Verify**: selftest inside the frozen runtime (assert every patched method is bound, assert `NetworkGuard` reports enabled without touching routes), then a real launch test checking window styles/rectangle, foreground behavior of another application, external connectivity, and that routes, proxy registry/WinHTTP, IPv6 bindings and AV processes remain unchanged.

### Method & why it was chosen

- **Patch only the client binary** — nothing on the OS: no `hosts`, no firewall rules, no route edits, no proxy registry writes, no AV whitelist changes. This is inherently reversible (keep the original exe) and does not affect any other application.
- **Replace only the `main` entry, keep PYZ intact** — minimal diff, fewer failure modes than bytecode surgery on a dozen modules; a fresh wrapper wraps the untouched original entry.
- **Monkeypatch at class level rather than rewriting the UI** — all Qt widget/toolbar/download logic remains original; only the intrusive methods are neutralised.
- **Keep status-API semantics** — the exam page is told what it expects to hear (`isolation enabled`, `prevent_switch` state tracked), so no JS-side error paths are triggered.
- **No UAC / no admin rights needed after patching** — every privileged operation was removed, so the entry helper returns "already admin".
- *Alternatives rejected*: adjusting Windows routes/proxy/AV settings (system-wide side effects, breaks other apps, not portable); disabling services or the AV (unacceptable); patching PYZ bytecode for each function (bigger diff, fragile); injecting via external loader (needs extra files, breaks single-file replacement).

### What the patch changes

| Original behaviour | After patch |
|---|---|
| `WindowStaysOnTopHint` + `SetWindowPos(HWND_TOPMOST)` + 200 ms focus steal | Topmost flag cleared after construction; `_set_topmost` / `_force_foreground` / `_ensure_focus` are no-ops (toolbar refresh kept); first visible tick performs a normal maximize only |
| `showFullScreen()` kiosk fullscreen | `_do_fullscreen` does a one-time normal `showMaximized()`, leaves the taskbar visible and respects user un-maximizing |
| WinEvent hook minimizes other windows | `_install_focus_guard` is a no-op; hooks never installed |
| Low-level keyboard hook swallows `Alt+Tab` | `_install_win_key_block` is a no-op |
| Route blackhole / `/32` routes / IPv6 binding disable | `NetworkGuard.enable/disable/_add_block_routes/_add_host_route/_cleanup_host_routes` become no-ops; `enable` only flips the status flag; `_disable_ipv6` returns `False`; dynamic `/32` route addition disabled |
| System proxy (WinINET registry + WinHTTP `netsh`) and crash-recovery writes | `SystemProxy` write/restore/recover methods become no-ops; user's own proxy settings are never touched |
| Process guard kills blacklisted apps every second | `ProcessGuard._scan` is a no-op; no process is ever terminated |
| IFEO / CET mitigation write on startup | `_ensure_cet_exclusion` returns `False` |
| UAC elevation relaunch | `_is_admin_win32` returns `True`; runs with the current, non-elevated token |

**Preserved**: exam/homework page loading, QWebChannel bridge and all its methods, downloads to Desktop, switch-code toolbar, UA masking, certificate allowlist handling, VM/multi-monitor detection, single-instance mutex & IPC, "re-enter" flow, diagnostic logging.

### Verification summary (tested build v7.9.9)

- Real launch loads the exam portal (`loadFinished ok=True`).
- Main window is a **normal maximized** window: `topmost=False`, `IsZoomed=1`, rectangle leaves the taskbar visible.
- Bringing another application to the foreground and waiting several seconds: it stays foreground and is not minimized.
- While the client runs: external HTTPS requests from other processes still return `200`; the default route still points to the real gateway; `ProxyEnable` / `ProxyServer` / WinHTTP settings and every adapter's IPv6 binding are unchanged; the installed AV process remains alive.
- Terminating the client leaves no residual processes and no system changes.

## Repository layout

```
ExamClient/
├── ExamClient.exe                 # prebuilt patched launcher (v7.9.9, replace & use)
├── README.md                      # this file (English)
├── README.zh-CN.md                # 简体中文 README
├── docs/
│   ├── images/
│   │   ├── examclient-main.jpg          # screenshot: main window
│   │   ├── examclient-launch-dialog.png # screenshot: startup token dialog
│   │   └── examclient-icon.png          # application icon ("CG")
│   ├── PROJECT_INTRODUCTION.md    # full project introduction (English)
│   └── PROJECT_INTRODUCTION.zh-CN.md   # 项目介绍：原因 / 过程 / 方法（中文详细版）
├── src/
│   └── examclient_patch_main.py   # wrapper script that gets compiled into the patched `main` entry
├── tools/
│   ├── extract_archive.py         # read-only CArchive / PYZ inspector
│   └── build_patch.py             # rebuilds a patched exe from the original exe
└── LICENSE                        # MIT (code & docs; prebuilt exe excluded)
```

> The repository root contains the **prebuilt patched** `ExamClient.exe` for convenience (see [Download & use](#download--use-no-other-files-or-steps-needed)). The **original** vendor executable is not distributed here; you need to own the original client to use the patch.

## Building the patch yourself (optional, for auditing or other builds)

You only need this if you want to review/reproduce the build, or your client is a different build than v7.9.9.
Requirements: **CPython 3.12 x64** (standard library only), and a copy of the matching original `ExamClient.exe` (v7.9.9). The target directory keeps its original `_internal/` folder.

```bash
# 1. (optional) inspect the original archive
python tools/extract_archive.py path/to/original/ExamClient.exe --dump-dir extracted/

# 2. build a patched executable
py -3.12 tools/build_patch.py \
    --original path/to/original/ExamClient.exe \
    --output dist/ExamClient.exe
```

Why Python 3.12: the replacement entry is Python bytecode that must match the bundled `python312.dll`. `build_patch.py` parses the original exe, compiles `src/examclient_patch_main.py` together with the original `main` code object, writes it back as the `main` entry, rebuilds the TOC/cookie and drops the invalid signature. Everything else in the archive is preserved.

## Applying a self-built exe

1. Close the client completely (`ExamClient.exe` and its `QtWebEngineProcess.exe` children).
2. Back up the original `ExamClient.exe`.
3. Replace it with the built `ExamClient.exe` — **only the exe is needed**; the existing `_internal/` folder must be the original one from the same build.
4. Start the client as usual. No administrator/UAC prompt is required.

**Version check**: this patch targets the v7.9.9 build whose original `ExamClient.exe` is 2,272,624 bytes (SHA-256 `e9b59098122db65372863b2b724a6cc95ca3e83934ab5f988d7a4d5931663437`). If your copy differs, build against your own original exe.

**Rollback**: restore your backup of the original `ExamClient.exe`. Reinstalling or updating the client will overwrite the patch.

## FAQ

- **Does it affect the exam page?** No. The page, its JS, QWebChannel bridge methods and downloads work as before. Only local kiosk/network/process restrictions are removed. Note that the removal of anti-cheat-like controls may violate your institution's exam rules — see disclaimer.
- **Is the digital signature kept?** No. Modifying the executable invalidates Authenticode, so the signature is stripped. Windows may show a SmartScreen "unknown publisher" prompt once; choose "Run anyway".
- **Do I need to copy anything else besides `ExamClient.exe`?** No. As long as the target machine runs the same v7.9.9 build, download the single exe from this repo and replace the original `ExamClient.exe`. No scripts, Python, runtime, or registry changes are needed.
- **Is it safe that the repo hosts an exe?** The prebuilt binary is just the patched launcher (no original `_internal`, no installer); verify its SHA-256 above, or rebuild it yourself from `src/` + `tools/`.
- **Why not just turn off the AV / change routes?** Those are system-wide, persist beyond the client, and hurt other applications. The patch is local, reversible and portable.

## Privacy

This repository contains **no** user-identifying information: no local/public IP addresses, MAC addresses, hostnames, usernames, institution names, exam URLs, personal file paths or credentials. Vendor-specific secrets discovered during research (e.g., a hard-coded token-signing key and the certificate-error override) are intentionally **not published**. All verification notes are phrased generically.

## Disclaimer

This project is provided for **interoperability, accessibility and security research on software you legally own**, and for personal study. It removes client-side restrictions; using it may conflict with your school's or platform's exam rules. You are solely responsible for complying with the rules of any exam or assignment you take and with applicable laws. The authors do not encourage academic misconduct and accept no liability for misuse or for any consequences of using a modified client.

## License

[MIT](LICENSE) — applies to the code and documentation in this repository only. The prebuilt `ExamClient.exe` is a modified copy of third-party software and is **not** covered by the MIT license; it is provided only as a convenience patch for owners of the original client, and the original rights holder retains all rights to the original code.
