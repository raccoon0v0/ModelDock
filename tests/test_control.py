"""Automated checks for the portable ModelDock v1.1 core and Qt surfaces.

Run from the project root with::

    python -m unittest discover -s tests -v

No running model, fixed D:\\ paths, or network connection is required.
"""

from __future__ import annotations

import os
import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
PROJECT = Path(__file__).resolve().parent.parent
if str(PROJECT) not in sys.path:
    sys.path.insert(0, str(PROJECT))

from PySide6.QtWidgets import QApplication  # noqa: E402

from modeldock import __version__  # noqa: E402
from modeldock.backend import APP_VERSION, ModelBackend, ModelRegistry, ModelSpec, _palette, default_data_dir, infer_quantization  # noqa: E402
from modeldock.dialogs import ConfirmDialog, LogDialog, ModelDialog  # noqa: E402
from modeldock.shortcut import _ps_quote, ensure_desktop_shortcut  # noqa: E402
from modeldock.window import MainWindow  # noqa: E402


def make_spec(registry: ModelRegistry, tmp: Path, *, model_id: str = "demo", port: int = 19001) -> ModelSpec:
    engine = tmp / "llama-server.exe"
    model = tmp / "Demo-8B-UD-Q4_K_XL.gguf"
    mmproj = tmp / "mmproj-F16.gguf"
    for file in (engine, model, mmproj):
        file.write_bytes(b"fixture")
    accent = _palette(0)
    return ModelSpec(
        id=model_id,
        name="Demo 8B · 本地",
        subtitle="GGUF · 测试",
        description="临时目录中的可移植模型测试夹具。",
        badge_top="DEMO",
        badge_bottom="GGUF",
        accent=accent["accent"],
        accent_hover=accent["accent_hover"],
        accent_pressed=accent["accent_pressed"],
        badge_gradient=tuple(accent["badge_gradient"]),
        port=port,
        api_model="demo-8b",
        executable=engine,
        model_path=model,
        mmproj_path=mmproj,
        ctx_size=8192,
        gpu_layers="auto",
        extra_args=("--no-mmap", "--temp", "0.7"),
        base_dir=registry.runtime_dir,
        startup_timeout=30,
    )


class RegistryTests(unittest.TestCase):
    def setUp(self) -> None:
        self._temp = tempfile.TemporaryDirectory(prefix="modeldock-test-")
        self.root = Path(self._temp.name)
        self.registry = ModelRegistry(data_dir=self.root / "profile")

    def tearDown(self) -> None:
        self._temp.cleanup()

    def test_package_and_registry_versions_are_consistent(self) -> None:
        self.assertEqual(__version__, APP_VERSION)
        self.assertEqual(__version__, "1.1.1")

    def test_empty_registry_is_created_portably(self) -> None:
        self.assertEqual(self.registry.models, [])
        self.assertEqual(self.registry.config_path, self.root / "profile" / "models.json")
        self.assertTrue(self.registry.config_path.is_file())
        self.assertNotIn("D:\\dsh-home", self.registry.config_path.read_text(encoding="utf-8"))

    def test_roundtrip_and_paths(self) -> None:
        spec = make_spec(self.registry, self.root)
        self.registry.upsert(spec)
        reloaded = ModelRegistry(data_dir=self.root / "profile")
        self.assertEqual(len(reloaded.models), 1)
        got = reloaded.models[0]
        self.assertEqual(got.id, "demo")
        self.assertEqual(got.executable, spec.executable)
        self.assertEqual(got.model_path, spec.model_path)
        self.assertEqual(got.mmproj_path, spec.mmproj_path)
        self.assertEqual(got.extra_args, spec.extra_args)
        self.assertEqual(got.metrics[0], ("量化格式", "UD-Q4_K_XL"))
        self.assertEqual(got.metrics[2], ("推理配置", "GPU 自动适配"))
        self.assertEqual(got.command()[0], str(spec.executable))
        self.assertIn("--mmproj", got.command())
        self.assertIn("--gpu-layers", got.command())
        self.assertEqual(tuple(got.command()[-5:]), ("--gpu-layers", "auto", *got.extra_args))

    def test_duplicate_port_and_id_generation(self) -> None:
        first = make_spec(self.registry, self.root, model_id="demo", port=19001)
        self.registry.upsert(first)
        self.assertEqual(self.registry.next_id("Demo 8B"), "demo-8b")
        self.registry.upsert(make_spec(self.registry, self.root, model_id="demo-8b", port=19003))
        self.assertEqual(self.registry.next_id("Demo 8B"), "demo-8b-2")
        self.registry.remove("demo-8b")
        self.assertRegex(self.registry.next_id("中文模型"), r"^model-[0-9a-f]{8}$")
        self.assertEqual(self.registry.next_id("ModelDock"), "modeldock")
        second = make_spec(self.registry, self.root, model_id="other", port=19001)
        with self.assertRaisesRegex(ValueError, "已被模型"):
            self.registry.upsert(second)
        second = make_spec(self.registry, self.root, model_id="other", port=19002)
        self.registry.upsert(second)
        self.assertEqual(len(self.registry.models), 2)
        self.registry.remove("demo")
        self.assertEqual([m.id for m in self.registry.models], ["other"])
        self.assertTrue(first.model_path.is_file())

    def test_validation_and_inference_helpers(self) -> None:
        spec = make_spec(self.registry, self.root)
        self.assertEqual(spec.validation_errors(), [])
        self.assertEqual(infer_quantization("GLM-4.7-Flash-UD-Q4_K_XL.gguf"), "UD-Q4_K_XL")
        self.assertEqual(infer_quantization("Gemma-4-12B-QAT-Q4_0.gguf"), "Q4_0")
        broken = ModelSpec(**{**spec.__dict__, "port": 80, "api_model": "bad alias", "executable": self.root / "missing.exe"})
        errors = broken.validation_errors()
        self.assertTrue(any("端口" in e for e in errors))
        self.assertTrue(any("别名" in e for e in errors))
        self.assertTrue(any("引擎" in e for e in errors))


class BackendUnitTests(unittest.TestCase):
    def setUp(self) -> None:
        self._temp = tempfile.TemporaryDirectory(prefix="modeldock-test-")
        self.root = Path(self._temp.name)
        self.registry = ModelRegistry(data_dir=self.root / "profile")
        self.backend = ModelBackend(self.registry)

    def tearDown(self) -> None:
        self._temp.cleanup()

    def test_port_matching_is_exact(self) -> None:
        self.assertTrue(self.backend._command_uses_port(["llama-server", "--port", "18435"], 18435))
        self.assertFalse(self.backend._command_uses_port(["llama-server", "--port", "184350"], 18435))
        self.assertTrue(self.backend._command_uses_port(["llama-server", "--port=18435"], 18435))

    def test_health_failures_and_stopped_inspection_are_clean(self) -> None:
        import socket

        with socket.socket() as sock:
            sock.bind(("127.0.0.1", 0))
            free_port = sock.getsockname()[1]
        spec = make_spec(self.registry, self.root, port=free_port)
        self.assertFalse(self.backend.is_healthy(spec, timeout=0.15))
        state = self.backend.inspect(spec)
        self.assertEqual(state["state"], "stopped")
        self.assertIsNone(state["pid"])
        self.assertFalse(state["healthy"])

    def test_log_tail_and_error_extraction(self) -> None:
        log = self.root / "sample.log"
        log.write_text("line 1\nlast line\n", encoding="utf-8")
        self.assertEqual(self.backend.read_log_tail(log), "line 1\nlast line")
        self.assertIn("PORT_REFUSED", self.backend._clean_error("noise\nError: PORT_REFUSED\ntrailing info"))
        self.assertEqual(self.backend._clean_error(""), "操作未完成，请查看模型日志。")

    def test_resources_shape(self) -> None:
        resources = self.backend.resources()
        self.assertGreater(resources["ram_total"], 0)
        self.assertGreaterEqual(resources["ram_used"], 0)
        self.assertIn("gpu", resources)

    def test_activity_log_is_data_dir_local(self) -> None:
        self.backend.record_activity("fixture", "hello 世界")
        self.assertIn("[fixture] hello 世界", self.backend.activity_log.read_text(encoding="utf-8"))
        self.assertEqual(self.backend.activity_log.parent, self.registry.runtime_dir)


class QtSurfaceTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        cls.app = QApplication.instance() or QApplication(["modeldock-tests"])

    def setUp(self) -> None:
        self._temp = tempfile.TemporaryDirectory(prefix="modeldock-qt-")
        self.root = Path(self._temp.name)
        self.registry = ModelRegistry(data_dir=self.root / "profile")
        self.backend = ModelBackend(self.registry)

    def tearDown(self) -> None:
        self._temp.cleanup()

    def test_empty_window_and_dynamic_cards(self) -> None:
        window = MainWindow(self.registry, self.backend, start_monitor=False)
        self.assertEqual(window.engine_label.text(), "等待添加模型")
        self.assertIsNotNone(window.empty_panel)
        self.assertEqual(window.cards, {})

        spec = make_spec(self.registry, self.root)
        self.registry.upsert(spec)
        window._rebuild_cards()
        self.assertEqual(list(window.cards), ["demo"])
        self.assertIsNone(window.empty_panel)
        card = window.cards["demo"]
        self.assertEqual(card.title_label.text(), "Demo 8B · 本地")
        self.assertEqual(window.engine_label.text(), "模型均已停止")
        self.assertTrue(card.start_button.isEnabled())
        window._snapshots["demo"] = {"id": "demo", "state": "running", "healthy": True, "pid": 1234, "rss_bytes": 1024 ** 3}
        window._resources = {"gpu": {"used_mib": 4096, "total_mib": 8192, "utilization": 20, "temperature": 50}}
        window._render_cards()
        self.assertEqual(window.engine_label.text(), "1 个模型运行中")
        self.assertTrue(card.stop_button.isEnabled())
        self.assertFalse(card.edit_button.isEnabled())
        self.assertFalse(card.delete_button.isEnabled())
        window._anim_timer.stop()
        window.close()

    def test_model_dialog_creates_portable_model(self) -> None:
        engine = self.root / "Some Folder" / "llama-server.exe"
        model = self.root / "My Model-Q4_K_M.gguf"
        engine.parent.mkdir()
        engine.write_bytes(b"fixture")
        model.write_bytes(b"fixture")
        dialog = ModelDialog(self.registry)
        dialog.name_edit.setText("My Model · 本地")
        dialog.subtitle_edit.setText("GGUF · 测试")
        dialog.engine_edit.setText(str(engine))
        dialog.model_edit.setText(str(model))
        dialog.port_spin.setValue(19123)
        dialog.ctx_spin.setValue(4096)
        dialog.gpu_combo.setCurrentText("0")
        dialog.args_edit.setText("--temp 0.6 --no-mmap")
        dialog._save()
        self.assertIsNotNone(dialog.result_spec)
        self.assertEqual(len(self.registry.models), 1)
        saved = self.registry.models[0]
        self.assertEqual(saved.port, 19123)
        self.assertEqual(saved.ctx_size, 4096)
        self.assertEqual(saved.gpu_layers, "0")
        self.assertEqual(saved.extra_args, ("--temp", "0.6", "--no-mmap"))
        self.assertEqual(saved.executable, engine.resolve())
        self.assertEqual(saved.description, "My Model · 本地 · 由本机 llama.cpp 提供服务的 GGUF 模型，数据只在本机处理。")
        self.assertEqual(saved.metrics[2], ("推理配置", "仅 CPU 推理"))
        dialog.close()

    def test_log_dialog_and_confirm_dialog(self) -> None:
        log = self.root / "model.err.log"
        activity = self.root / "activity.log"
        log.write_text("model loaded\n", encoding="utf-8")
        activity.write_text("[demo] started\n", encoding="utf-8")
        dialog = LogDialog("Demo", log, activity, refresh_ms=10000)
        self.assertIn("model loaded", dialog.viewer.toPlainText())
        dialog._switch_tab("activity")
        self.assertIn("[demo] started", dialog.viewer.toPlainText())
        dialog.done(0)
        confirm = ConfirmDialog(None, title="测试确认", body="说明", confirm_text="继续", eyebrow="提示")
        self.assertEqual(confirm.objectName(), "messageDialog")
        self.assertEqual(confirm.findChild(type(dialog.dialog_title), "dialogTitle").text(), "测试确认")
        confirm.close()

    def test_source_run_does_not_touch_desktop(self) -> None:
        ok, message = ensure_desktop_shortcut("ModelDock")
        self.assertFalse(ok)
        self.assertIn("源码模式", message)


class PortableEnvironmentTests(unittest.TestCase):
    """First-run behavior must not assume this developer machine's profile or paths."""

    def setUp(self) -> None:
        self._temp = tempfile.TemporaryDirectory(prefix="ModelDock-portable-")
        self.root = Path(self._temp.name)

    def tearDown(self) -> None:
        self._temp.cleanup()

    def test_explicit_data_dir_override(self) -> None:
        target = self.root / "自定义 数据"
        with patch.dict(os.environ, {"MODELDOCK_DATA_DIR": str(target)}, clear=True):
            self.assertEqual(default_data_dir(), target.resolve())

    def test_packaged_first_launch_writes_beside_exe(self) -> None:
        app = self.root / "已解压 便携版" / "ModelDock.exe"
        app.parent.mkdir()
        app.write_bytes(b"fixture")
        with patch.object(sys, "frozen", True, create=True), patch.object(sys, "executable", str(app)), patch.dict(os.environ, {}, clear=True):
            self.assertEqual(default_data_dir(), app.parent / "data")
            self.assertTrue((app.parent / "data").is_dir())

    def test_packaged_read_only_location_falls_back_to_localappdata(self) -> None:
        app = self.root / "read only" / "ModelDock.exe"
        app.parent.mkdir()
        app.write_bytes(b"fixture")
        local = self.root / "Local App Data"
        with (
            patch.object(sys, "frozen", True, create=True),
            patch.object(sys, "executable", str(app)),
            patch.dict(os.environ, {"LOCALAPPDATA": str(local)}, clear=True),
            patch.object(Path, "write_text", side_effect=PermissionError("read-only medium")),
        ):
            self.assertEqual(default_data_dir(), local / "ModelDock")

    @unittest.skipUnless(sys.platform == "win32", "Windows .lnk integration")
    def test_packaged_shortcut_unicode_desktop_and_move_repair(self) -> None:
        desktop = self.root / "桌面 O'Brien 便携测试"
        first = self.root / "旧位置 with space" / "ModelDock.exe"
        first.parent.mkdir()
        first.write_bytes(b"fixture")
        env = {"MODELDOCK_DESKTOP_DIR": str(desktop), "MODELDOCK_NO_SHORTCUT": "0"}
        with patch.object(sys, "frozen", True, create=True), patch.object(sys, "executable", str(first)), patch.dict(os.environ, env, clear=False):
            ok, message = ensure_desktop_shortcut("ModelDock")
            self.assertTrue(ok, message)
            self.assertIn("已创建", message)
            self.assertIn(str(desktop), message)
            self.assertEqual(self._read_shortcut(desktop / "ModelDock.lnk")["TargetPath"], str(first.resolve()))

            moved = self.root / "新位置 Q4_K_XL & 中文" / "ModelDock.exe"
            moved.parent.mkdir()
            moved.write_bytes(b"fixture")
            with patch.object(sys, "executable", str(moved)):
                ok, message = ensure_desktop_shortcut("ModelDock")
                self.assertTrue(ok, message)
                self.assertIn("已更新", message)
                props = self._read_shortcut(desktop / "ModelDock.lnk")
                self.assertEqual(props["TargetPath"], str(moved.resolve()))
                self.assertEqual(props["WorkingDirectory"], str(moved.parent.resolve()))
                self.assertTrue(props["IconLocation"].lower().startswith(str(moved.resolve()).lower()))
                self.assertIn("ModelDock", props["Description"])

    @staticmethod
    def _read_shortcut(link: Path) -> dict[str, str]:
        script = "\n".join([
            "$ErrorActionPreference = 'Stop'",
            "[Console]::OutputEncoding = New-Object System.Text.UTF8Encoding($false)",
            f"$link = (New-Object -ComObject WScript.Shell).CreateShortcut({_ps_quote(str(link))})",
            "@{TargetPath=$link.TargetPath; WorkingDirectory=$link.WorkingDirectory; IconLocation=$link.IconLocation; Description=$link.Description} | ConvertTo-Json -Compress",
        ])
        completed = subprocess.run(
            ["powershell.exe", "-NoLogo", "-NoProfile", "-NonInteractive", "-EncodedCommand", __import__("base64").b64encode(script.encode("utf-16le")).decode("ascii")],
            capture_output=True,
            timeout=20,
            check=True,
        )
        return json.loads(completed.stdout.decode("utf-8-sig").strip())


if __name__ == "__main__":
    unittest.main(verbosity=2)
