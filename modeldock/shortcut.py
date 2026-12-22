"""Create or repair the Windows desktop shortcut for a packaged ModelDock."""

from __future__ import annotations

import base64
import os
import shutil
import subprocess
import sys
from pathlib import Path


def _ps_quote(value: str) -> str:
    return "'" + value.replace("'", "''") + "'"


def _powershell_executable() -> str:
    """Prefer the built-in Windows PowerShell even when PATH is restricted."""
    system_root = os.environ.get("SystemRoot") or os.environ.get("WINDIR") or ""
    if system_root:
        candidate = Path(system_root) / "System32" / "WindowsPowerShell" / "v1.0" / "powershell.exe"
        if candidate.is_file():
            return str(candidate)
    return shutil.which("powershell.exe") or "powershell.exe"


def ensure_desktop_shortcut(app_name: str = "ModelDock") -> tuple[bool, str]:
    """Ensure a .lnk on the current user's desktop points at this executable.

    The shortcut follows the real Desktop known-folder (including OneDrive or
    a relocated desktop), sets the app icon and quoting-safe paths.  Returns
    ``(created_or_updated, message)``.  Never raises on missing PowerShell.
    """
    if sys.platform != "win32":
        return False, "当前平台无需创建桌面快捷方式。"
    if os.environ.get("MODELDOCK_NO_SHORTCUT", "").strip() not in {"", "0", "false", "False"}:
        return False, "本次运行已跳过快捷方式。"
    if not getattr(sys, "frozen", False):
        return False, "源码模式跳过快捷方式，发布包会自动创建。"

    target = Path(sys.executable).resolve()
    workdir = target.parent
    name = f"{app_name}.lnk"
    # Production uses the real known Desktop folder (including OneDrive/redirected
    # desktops). The override is useful for managed desktops and isolated smoke tests.
    desktop_override = os.environ.get("MODELDOCK_DESKTOP_DIR", "").strip()
    if desktop_override:
        desktop_dir = Path(os.path.expandvars(os.path.expanduser(desktop_override))).resolve()
        try:
            desktop_dir.mkdir(parents=True, exist_ok=True)
        except OSError as exc:
            return False, f"无法访问快捷方式目标目录：{exc}"
        desktop_expression = _ps_quote(str(desktop_dir))
    else:
        desktop_expression = "[Environment]::GetFolderPath('Desktop')"

    script = "\n".join(
        [
            "$ErrorActionPreference = 'Stop'",
            # Windows PowerShell 5 writes redirected output in the OEM code page
            # unless told otherwise. Explicit UTF-8 keeps Chinese/Unicode paths intact.
            "[Console]::OutputEncoding = New-Object System.Text.UTF8Encoding($false)",
            "$OutputEncoding = [Console]::OutputEncoding",
            f"$desktop = {desktop_expression}",
            "if ([string]::IsNullOrWhiteSpace($desktop)) { throw 'Windows desktop folder is unavailable' }",
            "if (-not (Test-Path -LiteralPath $desktop -PathType Container)) { throw 'Windows desktop folder does not exist' }",
            f"$linkPath = Join-Path $desktop {_ps_quote(name)}",
            "$shell = New-Object -ComObject WScript.Shell",
            "$oldTarget = ''",
            "if (Test-Path -LiteralPath $linkPath) { try { $oldTarget = $shell.CreateShortcut($linkPath).TargetPath } catch {} }",
            "$link = $shell.CreateShortcut($linkPath)",
            f"$link.TargetPath = {_ps_quote(str(target))}",
            f"$link.WorkingDirectory = {_ps_quote(str(workdir))}",
            f"$link.IconLocation = {_ps_quote(str(target) + ',0')}",
            "$link.Description = 'ModelDock - 本地 AI 模型管家'",
            "$link.Arguments = ''",
            "$link.WindowStyle = 1",
            "$link.Save()",
            "if (-not (Test-Path -LiteralPath $linkPath)) { throw 'shortcut was not created' }",
            "Write-Output ('SHORTCUT_OK|' + $linkPath + '|' + $oldTarget)",
        ]
    )
    try:
        encoded = base64.b64encode(script.encode("utf-16le")).decode("ascii")
        completed = subprocess.run(
            [_powershell_executable(), "-NoLogo", "-NoProfile", "-NonInteractive", "-ExecutionPolicy", "Bypass", "-EncodedCommand", encoded],
            capture_output=True,
            timeout=20,
            creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0),
        )
        stdout = completed.stdout.decode("utf-8", "replace").strip()
        if completed.returncode == 0 and stdout.startswith("SHORTCUT_OK|"):
            parts = stdout.split("|", 2)
            link_path = parts[1] if len(parts) > 1 else name
            old_target = parts[2] if len(parts) > 2 else ""
            action = "已更新" if old_target else "已创建"
            return True, f"桌面快捷方式{action}：{link_path}"
        stderr = completed.stderr.decode("utf-8", "replace").strip()
        return False, stderr[:240] or "桌面快捷方式创建失败。"
    except (OSError, subprocess.SubprocessError) as exc:
        return False, f"桌面快捷方式创建失败：{exc}"
