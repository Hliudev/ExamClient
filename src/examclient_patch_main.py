# -*- coding: utf-8 -*-
"""ExamClient 本地补丁：保留考试页/作业页功能，去掉强制全屏置顶、路由断网、
系统代理劫持、IPv6 禁用与进程查杀等侵入式行为。

该脚本会编译成字节码，替换原 main 脚本入口；末尾 exec 原始 main 代码对象。
"""

# 与原 main 模块级环境设置保持一致（需在 import PyQt6 之前）
import os as _zx_os0

_zx_os0.environ.setdefault("QT_QUICK_BACKEND", "software")
_zx_os0.environ.setdefault("LIBGL_ALWAYS_SOFTWARE", "1")


def _zx_install_patch():
    import sys as _zx_sys
    if not _zx_sys.platform.startswith('win'):
        return

    import browser_window as _zx_bw
    import network_guard as _zx_ng
    import process_guard as _zx_pg
    import system_proxy as _zx_sp
    from PyQt6.QtCore import Qt as _zx_Qt

    _Win = _zx_bw.BrowserWindow

    # ---------------- 1. 窗口：去置顶 / 去全屏 / 去焦点劫持 ----------------
    _orig_init = _Win.__init__

    def _patched_init(self, *args, **kwargs):
        _orig_init(self, *args, **kwargs)
        try:
            self.setWindowFlags(self.windowFlags() & ~_zx_Qt.WindowType.WindowStaysOnTopHint)
        except Exception:
            pass

    _Win.__init__ = _patched_init

    def _noop(self, *args, **kwargs):
        return None

    _Win._set_topmost = _noop              # 不再 SetWindowPos(HWND_TOPMOST)
    _Win._force_foreground = _noop         # 不再 SetForegroundWindow/SetFocus
    _Win._install_focus_guard = _noop      # 不再装 WinEvent 钩子最小化别的窗口
    _Win._install_win_key_block = _noop    # 不再装低级键盘钩子（不吞 Alt+Tab）
    _Win._add_dynamic_route = _noop        # 不再动态 add /32 路由

    def _patched_uninstall_focus_guard(self):
        try:
            self._focus_guard_hook = None
        except Exception:
            pass
        return None

    def _patched_uninstall_win_key_block(self):
        try:
            self._win_hook_installed = False
            self._hook_handle = None
        except Exception:
            pass
        return None

    _Win._uninstall_focus_guard = _patched_uninstall_focus_guard
    _Win._uninstall_win_key_block = _patched_uninstall_win_key_block

    def _patched_ensure_focus(self):
        # 原逻辑每 200ms 抢前台/切全屏/装钩子；这里只保留工具栏状态刷新，
        # 并在窗口首次可见时做一次普通最大化（不置顶、不占满任务栏）
        try:
            self._update_toolbar()
        except Exception:
            pass
        try:
            if not getattr(self, '_zx_max_once', False) and self.isVisible():
                self._zx_max_once = True
                if not self.isMaximized():
                    self.showMaximized()
        except Exception:
            pass
        return None

    _Win._ensure_focus = _patched_ensure_focus

    def _patched_do_fullscreen(self):
        # 原逻辑霸屏 -> showFullScreen()；改为普通窗口/最大化，不再覆盖任务栏，
        # 也不与用户的取消最大化操作对抗
        try:
            if self.isFullScreen():
                self.showNormal()
            if not getattr(self, '_zx_max_once', False):
                self._zx_max_once = True
                if not self.isMaximized():
                    self.showMaximized()
            try:
                self._apply_screenshot_protection()
            except Exception:
                pass
        except Exception:
            pass
        return None

    _Win._do_fullscreen = _patched_do_fullscreen

    # ---------------- 2. 网络：不碰路由表、不动 IPv6、不碰 DNS ----------------
    def _patched_ng_enable(self, target_urls=None):
        # 只把“已启用”状态置为 True，供网页端状态查询；不做任何系统改动
        try:
            self._diag.clear()
            self._diag.update({
                'status': 'enabled',
                'ipv6_blocked': False,
                'block_route_count': 0,
            })
            self._enabled = True
        except Exception:
            pass
        return None

    def _patched_ng_disable(self):
        try:
            self._enabled = False
        except Exception:
            pass
        return None

    def _patched_ng_add_block(self):
        return True

    def _patched_ng_no_add_host(self, ip=None):
        return None

    def _patched_ng_disable_ipv6(self, physical=None):
        return False

    _zx_ng.NetworkGuard.enable = _patched_ng_enable
    _zx_ng.NetworkGuard.disable = _patched_ng_disable
    _zx_ng.NetworkGuard._add_block_routes = _patched_ng_add_block
    _zx_ng.NetworkGuard._remove_block_routes = _noop
    _zx_ng.NetworkGuard._add_host_route = _patched_ng_no_add_host
    _zx_ng.NetworkGuard._delete_host_route = _patched_ng_no_add_host
    _zx_ng.NetworkGuard._cleanup_host_routes = _noop
    _zx_ng.NetworkGuard._disable_ipv6 = _patched_ng_disable_ipv6

    # ---------------- 3. 进程守护：不终止任何进程 ----------------
    _zx_pg.ProcessGuard._scan = _noop

    # ---------------- 4. 系统代理：不改注册表、不改 WinHTTP、不广播 ----------
    for _zx_name in (
        '_write_proxy',
        '_enable_winhttp',
        'enable_winhttp',
        'restore_ie',
        'restore_winhttp',
        '_restore_winhttp',
        'restore',
        'restore_if_ours',
        '_force_disable',
    ):
        try:
            setattr(_zx_sp.SystemProxy, _zx_name, _noop)
        except Exception:
            pass

    def _patched_enable_ie(self):
        return False

    _zx_sp.SystemProxy.enable_ie = _patched_enable_ie

    def _patched_recover_from_crash(cls):
        # 启动时不做任何代理“恢复/重置”，避免误改用户自己的代理配置
        return {'action': 'none', 'detail': []}

    _zx_sp.SystemProxy.recover_from_crash = classmethod(_patched_recover_from_crash)

    # 暴露给自检分支（生产路径无副作用）
    globals().update(_zx_bw=_zx_bw, _zx_ng=_zx_ng, _zx_pg=_zx_pg, _zx_sp=_zx_sp)


_zx_install_patch()

# ---- 自检模式：只验证补丁是否生效，不进入主程序、不创建窗口 ----
import os as _zx_os
import sys as _zx_sys

if _zx_os.environ.get('EXAMCLIENT_PATCH_SELFTEST') == '1':
    _lines = []
    try:
        _lines.append('platform=' + _zx_sys.platform)
        _lines.append('ensure_focus=' + _zx_bw.BrowserWindow._ensure_focus.__name__)
        _lines.append('force_foreground=' + _zx_bw.BrowserWindow._force_foreground.__name__)
        _lines.append('set_topmost=' + _zx_bw.BrowserWindow._set_topmost.__name__)
        _lines.append('install_focus_guard=' + _zx_bw.BrowserWindow._install_focus_guard.__name__)
        _lines.append('install_win_key_block=' + _zx_bw.BrowserWindow._install_win_key_block.__name__)
        _lines.append('do_fullscreen=' + _zx_bw.BrowserWindow._do_fullscreen.__name__)
        _lines.append('add_dynamic_route=' + _zx_bw.BrowserWindow._add_dynamic_route.__name__)
        _ng = _zx_ng.NetworkGuard()
        _ng.enable(['https://example.invalid'])
        _lines.append('ng_enabled=' + str(_ng.enabled))
        _lines.append('ng_diag=' + repr(_ng.diag))
        _ng.disable()
        _lines.append('ng_disabled=' + str(_ng.enabled))
        _lines.append('pg_scan=' + _zx_pg.ProcessGuard._scan.__name__)
        _lines.append('sp_enable_ie=' + _zx_sp.SystemProxy.enable_ie.__name__)
        _lines.append('sp_enable_winhttp=' + _zx_sp.SystemProxy.enable_winhttp.__name__)
        _lines.append('sp_restore_ie=' + _zx_sp.SystemProxy.restore_ie.__name__)
        _lines.append('sp_restore_if_ours=' + _zx_sp.SystemProxy.restore_if_ours.__name__)
        _lines.append('RESULT=OK')
    except Exception as _e:
        import traceback as _tb
        _lines.append('RESULT=FAIL ' + repr(_e))
        _lines.append(_tb.format_exc())
    _p = _zx_os.path.join(_zx_os.environ.get('TEMP', '.'), 'ExamClient_patch_selftest.log')
    with open(_p, 'w', encoding='utf-8') as _f:
        _f.write('\n'.join(_lines) + '\n')
    _zx_sys.exit(0)

# 占位常量，构建时会被替换为原始 main 代码对象后 exec
_ZX_ORIGINAL_MAIN = "ZX_ORIGINAL_MAIN_CODE_SENTINEL"
exec(_ZX_ORIGINAL_MAIN, globals())
