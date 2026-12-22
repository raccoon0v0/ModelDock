"""Application entry point for the portable ModelDock desktop app."""

from __future__ import annotations

import ctypes
import sys
import threading
import traceback

from PySide6.QtWidgets import QApplication, QMessageBox

from modeldock.backend import ModelBackend, ModelRegistry
from modeldock.shortcut import ensure_desktop_shortcut
from modeldock.theme import make_app_font
from modeldock.window import MainWindow


def _install_exception_hook(log_file) -> None:
    def hook(exc_type, exc_value, exc_tb) -> None:
        text = "".join(traceback.format_exception(exc_type, exc_value, exc_tb))
        try:
            with open(log_file, "a", encoding="utf-8") as handle:
                handle.write("\n" + text)
        except OSError:
            pass
        sys.__excepthook__(exc_type, exc_value, exc_tb)

    sys.excepthook = hook


def _register_desktop_shortcut(window: MainWindow, backend: ModelBackend) -> None:
    """Register the shortcut off the GUI thread; failures never block startup."""
    try:
        shortcut_ok, shortcut_msg = ensure_desktop_shortcut("ModelDock")
    except Exception as exc:  # defensive: shortcut is a convenience, not a launch prerequisite
        shortcut_ok, shortcut_msg = False, f"桌面快捷方式创建失败：{exc}"
    backend.record_activity("桌面快捷方式", shortcut_msg)
    window.shortcut_status = (shortcut_ok, shortcut_msg)


def main(argv: list[str] | None = None) -> int:
    if sys.platform == "win32":
        try:
            ctypes.windll.shell32.SetCurrentProcessExplicitAppUserModelID("ModelDock.LocalModelManager")
        except Exception:
            pass
    app = QApplication(argv if argv is not None else sys.argv)
    app.setApplicationName("ModelDock")
    app.setApplicationDisplayName("ModelDock · 本地模型管家")
    app.setOrganizationName("ModelDock")
    app.setStyle("Fusion")
    app.setFont(make_app_font())
    try:
        registry = ModelRegistry()
        backend = ModelBackend(registry)
        registry.runtime_dir.mkdir(parents=True, exist_ok=True)
        _install_exception_hook(registry.runtime_dir / "desktop-errors.log")
        window = MainWindow(registry, backend)
        window.show()
        # Packaged builds self-register on the current user's real Desktop.
        # A moved folder repairs the shortcut target on its next normal launch.
        # Do it in the background: a cold PowerShell start must never delay the UI.
        if getattr(sys, "frozen", False):
            threading.Thread(
                target=_register_desktop_shortcut,
                args=(window, backend),
                name="ModelDockShortcut",
                daemon=True,
            ).start()
        return app.exec()
    except Exception as exc:
        QMessageBox.critical(
            None,
            "ModelDock 无法启动",
            f"启动时遇到问题：\n{exc}\n\n请检查配置与程序文件是否完整，然后重试。",
        )
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
