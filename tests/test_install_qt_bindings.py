"""Tests for the Install Qt Binding launch hook."""

from __future__ import annotations

import importlib
import logging
import sys
import types
from pathlib import Path

import pytest


def _import_hook_module(monkeypatch):
    client_path = Path(__file__).resolve().parents[1] / "client"
    monkeypatch.syspath_prepend(str(client_path))

    core_module = types.ModuleType("ayon_core")
    core_addon_module = types.ModuleType("ayon_core.addon")
    core_addon_module.AYONAddon = type("AYONAddon", (), {})
    core_addon_module.IHostAddon = type("IHostAddon", (), {})
    core_module.addon = core_addon_module
    monkeypatch.setitem(sys.modules, "ayon_core", core_module)
    monkeypatch.setitem(sys.modules, "ayon_core.addon", core_addon_module)

    applications_module = types.ModuleType("ayon_applications")
    applications_module.LaunchTypes = types.SimpleNamespace(local="local")
    applications_module.PreLaunchHook = type("PreLaunchHook", (), {})
    monkeypatch.setitem(sys.modules, "ayon_applications", applications_module)
    monkeypatch.delitem(
        sys.modules, "ayon_equalizer.hooks.pre_install_qt_bindings",
        raising=False)
    return importlib.import_module(
        "ayon_equalizer.hooks.pre_install_qt_bindings")


def _stub_pywin32(monkeypatch, calls):
    def shell_execute_ex(**kwargs):
        calls.append(kwargs)
        return {"hProcess": "handle"}

    modules = {
        "pywintypes": {"error": type("error", (Exception,), {})},
        "win32con": {"SW_SHOWNORMAL": 1},
        "win32event": {
            "INFINITE": -1,
            "WaitForSingleObject": lambda *_args: None,
        },
        "win32process": {"GetExitCodeProcess": lambda _handle: 0},
        "win32comext": {},
        "win32comext.shell": {},
        "win32comext.shell.shellcon": {"SEE_MASK_NOCLOSEPROCESS": 64},
        "win32comext.shell.shell": {"ShellExecuteEx": shell_execute_ex},
    }
    for name, attrs in modules.items():
        module = types.ModuleType(name)
        for key, value in attrs.items():
            setattr(module, key, value)
        monkeypatch.setitem(sys.modules, name, module)
    sys.modules["win32comext"].shell = sys.modules["win32comext.shell"]
    sys.modules["win32comext.shell"].shellcon = (
        sys.modules["win32comext.shell.shellcon"])
    sys.modules["win32comext.shell"].shell = (
        sys.modules["win32comext.shell.shell"])


@pytest.mark.parametrize(
    ("py_version", "expected_binding"),
    [(10, "PySide2"), (11, "PySide6")],
)
def test_windows_installs_binding_matching_python_version(
        monkeypatch, tmp_path, py_version, expected_binding):
    hook_module = _import_hook_module(monkeypatch)
    calls = []
    _stub_pywin32(monkeypatch, calls)
    monkeypatch.setattr(hook_module, "system", lambda: "Windows")

    tde4_root = tmp_path / f"3de4_py3{py_version}"
    python_dir = tde4_root / "sys_data" / f"py3{py_version}_inst"
    python_dir.mkdir(parents=True)
    (python_dir / "python.exe").touch()

    hook = hook_module.InstallQtBinding.__new__(hook_module.InstallQtBinding)
    hook.log = logging.getLogger("test")
    hook.launch_context = types.SimpleNamespace(
        executable=types.SimpleNamespace(
            executable_path=str(tde4_root / "bin" / "3de4.exe")),
        env={"TDE4_ROOT": str(tde4_root)},
    )
    monkeypatch.setattr(
        hook, "is_pyside_installed", lambda *_args: False)

    hook._execute()  # noqa: SLF001

    assert len(calls) == 1
    assert calls[0]["lpParameters"].split()[-1] == expected_binding
