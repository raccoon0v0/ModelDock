"""Main window for ModelDock: a portable, resource-aware local model console."""

from __future__ import annotations

import ctypes
import sys
import threading
import time

from PySide6.QtCore import QThread, QTimer, Qt, Signal
from PySide6.QtGui import QCloseEvent, QIcon
from PySide6.QtWidgets import (
    QApplication,
    QDialog,
    QFrame,
    QGridLayout,
    QHBoxLayout,
    QLabel,
    QMainWindow,
    QPushButton,
    QScrollArea,
    QSizePolicy,
    QVBoxLayout,
    QWidget,
)

from .backend import APP_VERSION, ActionResult, ModelBackend, ModelRegistry, ModelSpec
from .dialogs import ConfirmDialog, LogDialog, ModelDialog
from .theme import (
    ACCENT,
    DANGER,
    INFO,
    SUCCESS,
    TEXT_DIM,
    WARNING,
    app_stylesheet,
    icon_path,
)
from .widgets import BrandMark, ModelCard, ResourceMeter, rgba


class MonitorThread(QThread):
    """Off-thread, read-only sampler. It never blocks painting or clicking."""

    snapshotReady = Signal(dict)

    def __init__(self, backend: ModelBackend, interval: float = 2.0, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.backend = backend
        self.interval = interval
        self._stop_event = threading.Event()

    def stop(self) -> None:
        self._stop_event.set()

    def run(self) -> None:
        while not self._stop_event.is_set():
            started = time.monotonic()
            models = {spec.id: self.backend.inspect(spec) for spec in self.backend.registry.models}
            resources = self.backend.resources()
            if self._stop_event.is_set():
                break
            self.snapshotReady.emit({"models": models, "resources": resources, "at": time.time()})
            remaining = max(0.15, self.interval - (time.monotonic() - started))
            self._stop_event.wait(remaining)


class ActionWorker(QThread):
    """Run native process start/stop operations without freezing the UI."""

    completed = Signal(object)

    def __init__(
        self,
        backend: ModelBackend,
        jobs: list[tuple[ModelSpec, str]],
        parent: QWidget | None = None,
    ) -> None:
        super().__init__(parent)
        self.backend = backend
        self.jobs = jobs

    def run(self) -> None:
        results: list[ActionResult] = []
        for spec, action in self.jobs:
            try:
                result = self.backend.run_action(spec, action)
            except Exception as exc:  # a worker failure is always reported to the UI
                result = ActionResult(
                    ok=False,
                    model_id=spec.id,
                    action=action,
                    message=f"{action} 操作遇到未预期的问题：{exc}",
                )
            results.append(result)
            if not result.ok:
                break
        self.completed.emit(results)


class Toast(QFrame):
    """Short, non-blocking feedback message, positioned in the footer."""

    def __init__(self, parent: QWidget) -> None:
        super().__init__(parent)
        self.setAttribute(Qt.WidgetAttribute.WA_TransparentForMouseEvents, True)
        self.setObjectName("toast")
        layout = QHBoxLayout(self)
        layout.setContentsMargins(18, 10, 18, 10)
        self.label = QLabel("")
        self.label.setStyleSheet("color: #E5F5FF; font-size: 12px; font-weight: 600;")
        layout.addWidget(self.label)
        self.timer = QTimer(self)
        self.timer.setSingleShot(True)
        self.timer.timeout.connect(self.hide)
        self.hide()

    def show_message(self, text: str, kind: str = "success") -> None:
        color = {"success": SUCCESS, "warning": WARNING, "error": DANGER, "info": INFO}.get(kind, ACCENT)
        icon = {"success": "✓", "warning": "●", "error": "!", "info": "i"}.get(kind, "✓")
        self.label.setText(f"{icon}   {text}")
        self.setStyleSheet(
            f"QFrame#toast {{ background-color: #162A3B; border: 1px solid {rgba(color, 126)}; border-radius: 13px; }}"
        )
        self.adjustSize()
        self.reposition()
        self.show()
        self.raise_()
        self.timer.start(3400)

    def reposition(self) -> None:
        parent = self.parentWidget()
        if parent is None:
            return
        width = max(self.width(), self.sizeHint().width())
        x = max(12, (parent.width() - width) // 2)
        # Sit below the cards in the footer strip instead of covering hints.
        y = max(12, parent.height() - self.height() - 23)
        self.move(x, y)


class MainWindow(QMainWindow):
    def __init__(
        self,
        registry: ModelRegistry | None = None,
        backend: ModelBackend | None = None,
        start_monitor: bool = True,
    ) -> None:
        super().__init__()
        self.registry = registry or ModelRegistry()
        self.backend = backend or ModelBackend(self.registry)
        self._snapshots: dict[str, dict] = {
            spec.id: {"id": spec.id, "state": "stopped", "pid": None, "rss_bytes": 0}
            for spec in self.registry.models
        }
        self._resources: dict = {}
        self._busy: dict[str, str] = {}
        self._errors: dict[str, str] = {}
        self._action_worker: ActionWorker | None = None
        self._monitor: MonitorThread | None = None
        self._phase = 0.0
        self.cards: dict[str, ModelCard] = {}
        self.empty_panel: QFrame | None = None

        self.setWindowTitle("ModelDock · 本地模型管家")
        self.setMinimumSize(1080, 790)
        self.resize(1240, 860)
        icon_file = icon_path()
        if icon_file.is_file():
            self.setWindowIcon(QIcon(str(icon_file)))
        self.setStyleSheet(app_stylesheet())
        self._build_ui()

        self._anim_timer = QTimer(self)
        self._anim_timer.setInterval(85)
        self._anim_timer.timeout.connect(self._animate)

        self._rebuild_cards()
        self._update_resources(self._resources)
        if start_monitor:
            self._start_monitor()

    # ------------------------------------------------------------------ UI
    def _build_ui(self) -> None:
        root = QWidget()
        root.setObjectName("root")
        self.setCentralWidget(root)
        main = QVBoxLayout(root)
        main.setContentsMargins(30, 23, 30, 19)
        main.setSpacing(0)

        header = QHBoxLayout()
        header.setSpacing(13)
        header.addWidget(BrandMark())
        title_block = QVBoxLayout()
        title_block.setSpacing(0)
        title_row = QHBoxLayout()
        title_row.setSpacing(11)
        title = QLabel("ModelDock")
        title.setObjectName("appTitle")
        title_row.addWidget(title)
        tagline = QLabel("本地模型管家")
        tagline.setObjectName("appTag")
        title_row.addWidget(tagline)
        version = QLabel(f"v{APP_VERSION}")
        version.setObjectName("appVersion")
        version.setStyleSheet(f"color: {TEXT_DIM}; font-size: 11px; font-weight: 600; padding-top: 7px;")
        title_row.addWidget(version)
        title_row.addStretch(1)
        title_block.addLayout(title_row)
        subtitle = QLabel("一键启停本地 AI 模型  ·  实时掌握设备资源")
        subtitle.setObjectName("appSubtitle")
        title_block.addWidget(subtitle)
        header.addLayout(title_block)
        header.addStretch(1)

        self.add_button = QPushButton("＋  添加模型")
        self.add_button.setObjectName("addButton")
        self.add_button.setCursor(Qt.CursorShape.PointingHandCursor)
        self.add_button.setToolTip("添加本机已有的 llama-server.exe 与 GGUF 模型")
        self.add_button.clicked.connect(self._add_model)
        header.addWidget(self.add_button, 0, Qt.AlignmentFlag.AlignVCenter)

        self.engine_pill = QFrame()
        self.engine_pill.setObjectName("enginePill")
        self.engine_pill.setFixedHeight(36)
        pill_layout = QHBoxLayout(self.engine_pill)
        pill_layout.setContentsMargins(15, 0, 15, 0)
        pill_layout.setSpacing(8)
        self.engine_dot = QLabel("●")
        self.engine_dot.setStyleSheet(f"color: {TEXT_DIM}; font-size: 11px;")
        pill_layout.addWidget(self.engine_dot)
        self.engine_label = QLabel("模型均已停止")
        self.engine_label.setObjectName("engineText")
        pill_layout.addWidget(self.engine_label)
        header.addWidget(self.engine_pill, 0, Qt.AlignmentFlag.AlignVCenter)
        main.addLayout(header)
        main.addSpacing(18)

        resources = QFrame()
        resources.setObjectName("resourcePanel")
        resource_layout = QVBoxLayout(resources)
        resource_layout.setContentsMargins(24, 15, 24, 17)
        resource_layout.setSpacing(0)
        resource_head = QHBoxLayout()
        resource_head.setSpacing(8)
        eyebrow = QLabel("设备资源")
        eyebrow.setObjectName("sectionEyebrow")
        resource_head.addWidget(eyebrow)
        small = QLabel("SYSTEM / LIVE")
        small.setObjectName("sectionTiny")
        resource_head.addWidget(small)
        resource_head.addStretch(1)
        self.resource_live = QLabel("●  正在采样…")
        self.resource_live.setObjectName("resourceLive")
        resource_head.addWidget(self.resource_live)
        resource_layout.addLayout(resource_head)
        resource_layout.addSpacing(15)

        meters = QHBoxLayout()
        meters.setSpacing(34)
        self.vram_meter = ResourceMeter("GPU 显存", ("#2DD4BF", "#38BDF8"))
        self.ram_meter = ResourceMeter("系统内存", ("#60A5FA", "#818CF8"))
        self.util_meter = ResourceMeter("GPU 利用率", ("#A78BFA", "#F472B6"))
        for meter in (self.vram_meter, self.ram_meter, self.util_meter):
            meters.addWidget(meter, 1)
        resource_layout.addLayout(meters)
        main.addWidget(resources)
        main.addSpacing(18)

        self.scroll = QScrollArea()
        self.scroll.setObjectName("modelScroll")
        self.scroll.setWidgetResizable(True)
        self.scroll.setFrameShape(QFrame.Shape.NoFrame)
        self.scroll.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        self.cards_container = QWidget()
        self.cards_container.setObjectName("cardsContainer")
        self.cards_layout = QGridLayout(self.cards_container)
        self.cards_layout.setContentsMargins(0, 0, 3, 0)
        self.cards_layout.setHorizontalSpacing(18)
        self.cards_layout.setVerticalSpacing(16)
        self.scroll.setWidget(self.cards_container)
        main.addWidget(self.scroll, 1)
        main.addSpacing(15)

        footer = QHBoxLayout()
        footer.setSpacing(12)
        self.footer_hint = QLabel("一次运行一个模型，体验更稳  ·  关闭窗口不会停止正在运行的模型")
        self.footer_hint.setObjectName("footerHint")
        self.footer_hint.setSizePolicy(QSizePolicy.Policy.Ignored, QSizePolicy.Policy.Preferred)
        footer.addWidget(self.footer_hint, 1)
        self.stop_all_button = QPushButton("■  全部停止")
        self.stop_all_button.setObjectName("stopAllButton")
        self.stop_all_button.setCursor(Qt.CursorShape.PointingHandCursor)
        self.stop_all_button.setFocusPolicy(Qt.FocusPolicy.NoFocus)
        self.stop_all_button.setToolTip("停止所有由 ModelDock 管理的模型服务，并释放内存和显存")
        self.stop_all_button.clicked.connect(self._request_stop_all)
        footer.addWidget(self.stop_all_button)
        main.addLayout(footer)
        self.toast = Toast(root)

    def _clear_cards(self) -> None:
        while self.cards_layout.count():
            item = self.cards_layout.takeAt(0)
            widget = item.widget()
            if widget is not None:
                widget.deleteLater()
        self.cards.clear()
        self.empty_panel = None

    def _rebuild_cards(self) -> None:
        self._clear_cards()
        models = list(self.registry.models)
        self._snapshots = {
            spec.id: self._snapshots.get(spec.id, {"id": spec.id, "state": "stopped", "pid": None, "rss_bytes": 0, "healthy": False})
            for spec in models
        }
        if not models:
            panel = QFrame()
            panel.setObjectName("emptyPanel")
            panel.setMinimumHeight(390)
            interior = QVBoxLayout(panel)
            interior.setContentsMargins(42, 34, 42, 34)
            interior.setSpacing(0)
            interior.addStretch(1)
            mark = BrandMark(size=58)
            interior.addWidget(mark, 0, Qt.AlignmentFlag.AlignHCenter)
            interior.addSpacing(16)
            title = QLabel("还没有配置本地模型")
            title.setObjectName("emptyTitle")
            title.setAlignment(Qt.AlignmentFlag.AlignHCenter)
            interior.addWidget(title)
            interior.addSpacing(10)
            body = QLabel("ModelDock 负责管理任意本机 llama.cpp 模型。\n准备 llama-server.exe 与 GGUF 权重后，点击「添加模型」填入路径即可。")
            body.setObjectName("emptyBody")
            body.setAlignment(Qt.AlignmentFlag.AlignHCenter)
            body.setWordWrap(True)
            interior.addWidget(body)
            interior.addSpacing(22)
            add_first = QPushButton("＋  添加第一个本地模型")
            add_first.setObjectName("primaryButton")
            add_first.setCursor(Qt.CursorShape.PointingHandCursor)
            add_first.setMinimumWidth(230)
            add_first.clicked.connect(self._add_model)
            interior.addWidget(add_first, 0, Qt.AlignmentFlag.AlignHCenter)
            interior.addSpacing(14)
            note = QLabel("仅保存路径与启动参数，不会复制或上传模型权重。")
            note.setObjectName("hintLabel")
            note.setAlignment(Qt.AlignmentFlag.AlignHCenter)
            interior.addWidget(note)
            interior.addStretch(1)
            self.cards_layout.addWidget(panel, 0, 0, 1, 2)
            self.cards_layout.setColumnStretch(0, 1)
            self.cards_layout.setColumnStretch(1, 1)
            self.cards_layout.setRowStretch(0, 1)
            self.empty_panel = panel
        else:
            self.cards_layout.setColumnStretch(0, 1)
            self.cards_layout.setColumnStretch(1, 1)
            rows = (len(models) + 1) // 2
            for row in range(rows):
                self.cards_layout.setRowStretch(row, 1)
            for index, spec in enumerate(models):
                card = ModelCard(spec)
                card.startRequested.connect(self._request_start)
                card.stopRequested.connect(self._request_stop)
                card.copyRequested.connect(self._copy_api)
                card.logsRequested.connect(self._open_logs)
                card.editRequested.connect(self._edit_model)
                card.deleteRequested.connect(self._remove_model)
                row, column = divmod(index, 2)
                span = 2 if len(models) == 1 or (index == len(models) - 1 and len(models) % 2 == 1) else 1
                self.cards_layout.addWidget(card, row, column, 1, span)
                self.cards[spec.id] = card
        self.cards_container.updateGeometry()
        self._render_cards()

    # ------------------------------------------------------------- monitoring
    def _start_monitor(self) -> None:
        self._monitor = MonitorThread(self.backend, 2.0, self)
        self._monitor.snapshotReady.connect(self._on_snapshot)
        self._monitor.start()

    def _on_snapshot(self, data: dict) -> None:
        self._snapshots = data["models"]
        self._resources = data["resources"]
        self._update_resources(self._resources)
        self._render_cards()

    def _update_resources(self, resources: dict) -> None:
        gpu = resources.get("gpu") or {}
        if gpu:
            total_gb = float(gpu["total_mib"]) / 1024
            used_gb = float(gpu["used_mib"]) / 1024
            self.vram_meter.set_values(f"{used_gb:.1f} / {total_gb:.1f} GB", used_gb / max(total_gb, 0.001))
            util = int(gpu.get("utilization") or 0)
            temp = gpu.get("temperature")
            suffix = f"  ·  {temp}°C" if temp is not None else ""
            self.util_meter.set_values(f"{util}%{suffix}", util / 100)
            stamp = time.strftime("%H:%M:%S")
            self.resource_live.setText(f"●  实时监控   ·   GPU {temp if temp is not None else '—'}°C   ·   {stamp}")
        else:
            self.vram_meter.set_values("未检测到 NVIDIA GPU", 0)
            self.util_meter.set_values("不可用", 0)
            self.resource_live.setText(f"●  每 2 秒刷新   ·   {time.strftime('%H:%M:%S')}")
        total_bytes = float(resources.get("ram_total") or 0)
        used_bytes = float(resources.get("ram_used") or 0)
        if total_bytes > 0:
            used = used_bytes / (1024 ** 3)
            total = total_bytes / (1024 ** 3)
            self.ram_meter.set_values(f"{used:.1f} / {total:.1f} GB  ·  {used / total * 100:.0f}%", used / total)
        else:
            self.ram_meter.set_values("内存信息不可用", 0)

    # ---------------------------------------------------------------- rendering
    def _render_cards(self) -> None:
        locked = self._action_worker is not None
        for spec_id, card in self.cards.items():
            snapshot = self._snapshots.get(spec_id, {"id": spec_id, "state": "stopped"})
            card.render_state(
                snapshot,
                self._resources,
                self._busy.get(spec_id),
                self._errors.get(spec_id),
                locked=locked,
            )
        active = [
            spec_id
            for spec_id, snapshot in self._snapshots.items()
            if snapshot.get("state") in {"running", "loading"}
        ]
        loading = any(self._snapshots.get(spec_id, {}).get("state") == "loading" for spec_id in active)
        if not self.cards:
            self.engine_dot.setStyleSheet(f"color: {TEXT_DIM}; font-size: 11px;")
            self.engine_label.setText("等待添加模型")
        elif any(self._busy.get(spec_id) == "start" for spec_id in self.cards):
            self.engine_dot.setStyleSheet(f"color: {WARNING}; font-size: 11px;")
            self.engine_label.setText("正在加载模型")
        elif any(self._busy.get(spec_id) == "stop" for spec_id in self.cards):
            self.engine_dot.setStyleSheet(f"color: {WARNING}; font-size: 11px;")
            self.engine_label.setText("正在停止模型")
        elif loading:
            self.engine_dot.setStyleSheet(f"color: {WARNING}; font-size: 11px;")
            self.engine_label.setText("模型初始化中")
        elif active:
            self.engine_dot.setStyleSheet(f"color: {SUCCESS}; font-size: 11px;")
            self.engine_label.setText(f"{len(active)} 个模型运行中")
        else:
            self.engine_dot.setStyleSheet(f"color: {TEXT_DIM}; font-size: 11px;")
            self.engine_label.setText("模型均已停止")
        self.stop_all_button.setEnabled(bool(active) and not locked)
        self.stop_all_button.setText(f"■  全部停止  ({len(active)})" if active else "■  全部停止")
        self.add_button.setEnabled(not locked)
        animating = any(card.needs_animation() for card in self.cards.values())
        if animating and not self._anim_timer.isActive():
            self._anim_timer.start()
        elif not animating and self._anim_timer.isActive():
            self._anim_timer.stop()

    def _animate(self) -> None:
        self._phase += 0.06
        for card in self.cards.values():
            card.tick(self._phase)
        if not any(card.needs_animation() for card in self.cards.values()):
            self._anim_timer.stop()

    # -------------------------------------------------------------- model CRUD
    def _add_model(self) -> None:
        if self._action_worker is not None:
            self.toast.show_message("请等待当前模型操作完成", "warning")
            return
        dialog = ModelDialog(self.registry, self)
        self._center(dialog)
        if dialog.exec() == QDialog.DialogCode.Accepted and dialog.result_spec is not None:
            spec = dialog.result_spec
            self._rebuild_cards()
            self.toast.show_message(f"已添加 {spec.name}，点击启动模型即可使用", "success")

    def _edit_model(self, model_id: str) -> None:
        if self._action_worker is not None:
            self.toast.show_message("请等待当前模型操作完成", "warning")
            return
        if self._snapshots.get(model_id, {}).get("state") != "stopped":
            self.toast.show_message("请先停止模型，再修改配置", "warning")
            return
        dialog = ModelDialog(self.registry, self, model_id=model_id)
        self._center(dialog)
        if dialog.exec() == QDialog.DialogCode.Accepted and dialog.result_spec is not None:
            spec = dialog.result_spec
            self._errors.pop(model_id, None)
            self._rebuild_cards()
            self.toast.show_message(f"已保存 {spec.name} 的配置", "success")

    def _remove_model(self, model_id: str) -> None:
        if self._action_worker is not None:
            self.toast.show_message("请等待当前模型操作完成", "warning")
            return
        if self._snapshots.get(model_id, {}).get("state") != "stopped":
            self.toast.show_message("请先停止模型，再移除配置", "warning")
            return
        spec = self.registry.by_id(model_id)
        dialog = ConfirmDialog(
            self,
            title=f"移除 {spec.name}？",
            body=(
                "只会从 ModelDock 的模型列表中移除这条配置，历史日志会保留。\n"
                "GGUF 权重、视觉投影文件与推理引擎都不会被删除，之后可以重新添加。"
            ),
            confirm_text="移除配置",
            cancel_text="保留模型",
            tone="danger",
            eyebrow="管理模型",
            eyebrow_color=WARNING,
        )
        self._center(dialog)
        if not dialog.exec():
            return
        try:
            self.registry.remove(model_id)
        except OSError as exc:
            self.toast.show_message(f"移除失败：{exc}", "error")
            return
        self._snapshots.pop(model_id, None)
        self._errors.pop(model_id, None)
        self._rebuild_cards()
        self.toast.show_message(f"已移除 {spec.name} 的配置，模型文件未改动", "success")

    # -------------------------------------------------------------- actions
    def _request_start(self, model_id: str) -> None:
        if self._action_worker is not None:
            self.toast.show_message("请等待当前操作完成", "warning")
            return
        spec = self.registry.by_id(model_id)
        other = next(
            (
                s
                for s in self.registry.models
                if s.id != model_id and self._snapshots.get(s.id, {}).get("state") in {"running", "loading"}
            ),
            None,
        )
        jobs: list[tuple[ModelSpec, str]]
        busy: dict[str, str]
        if other is not None:
            dialog = ConfirmDialog(
                self,
                title="切换本地模型？",
                body=(
                    f"{other.name} 正在运行。\n"
                    f"继续将先停止它，再启动 {spec.name}，把有限的显存和内存留给新模型。\n\n"
                    "切换期间服务会短暂中断，所需时间取决于当前机器的加载速度。"
                ),
                confirm_text="切换并启动",
                cancel_text="暂不切换",
                tone="primary",
                eyebrow="切换模型",
                eyebrow_color=spec.accent,
            )
            self._center(dialog)
            if not dialog.exec():
                return
            jobs = [(other, "stop"), (spec, "start")]
            busy = {other.id: "stop", spec.id: "start"}
            for s in (other, spec):
                self._errors.pop(s.id, None)
        else:
            jobs = [(spec, "start")]
            busy = {spec.id: "start"}
            self._errors.pop(spec.id, None)
        self._launch_jobs(jobs, busy)

    def _request_stop(self, model_id: str) -> None:
        if self._action_worker is not None:
            self.toast.show_message("请等待当前操作完成", "warning")
            return
        spec = self.registry.by_id(model_id)
        self._errors.pop(model_id, None)
        self._launch_jobs([(spec, "stop")], {model_id: "stop"})

    def _request_stop_all(self) -> None:
        if self._action_worker is not None:
            self.toast.show_message("请等待当前操作完成", "warning")
            return
        active_specs = [
            spec
            for spec in self.registry.models
            if self._snapshots.get(spec.id, {}).get("state") in {"running", "loading"}
        ]
        if not active_specs:
            self.toast.show_message("当前没有正在运行的模型", "info")
            return
        names = "、".join(spec.name for spec in active_specs)
        dialog = ConfirmDialog(
            self,
            title="停止所有正在运行的模型？",
            body=(
                f"即将停止：{names}。\n"
                "正在处理的请求会结束，显存与内存将被释放。\n\n"
                "模型文件、推理引擎与配置都会保留。"
            ),
            confirm_text="全部停止",
            cancel_text="保持运行",
            tone="danger",
            eyebrow="释放资源",
            eyebrow_color=WARNING,
        )
        self._center(dialog)
        if not dialog.exec():
            return
        jobs = [(spec, "stop") for spec in active_specs]
        busy = {spec.id: "stop" for spec in active_specs}
        for spec in active_specs:
            self._errors.pop(spec.id, None)
        self._launch_jobs(jobs, busy)

    def _launch_jobs(self, jobs: list[tuple[ModelSpec, str]], busy: dict[str, str]) -> None:
        self._busy = dict(busy)
        worker = ActionWorker(self.backend, jobs, self)
        self._action_worker = worker
        worker.completed.connect(self._on_actions_done)
        self._render_cards()
        worker.start()

    def _on_actions_done(self, results: list[ActionResult]) -> None:
        worker = self.sender()
        self._busy.clear()
        failures: list[ActionResult] = []
        for result in results:
            spec = self.registry.by_id(result.model_id)
            self._snapshots[spec.id] = self.backend.inspect(spec)
            if result.ok:
                self._errors.pop(spec.id, None)
            else:
                self._errors[spec.id] = result.message
                failures.append(result)
        self._action_worker = None
        self._render_cards()
        if failures:
            failed = failures[0]
            spec = self.registry.by_id(failed.model_id)
            verb = "启动" if failed.action == "start" else "停止"
            dialog = ConfirmDialog(
                self,
                title=f"{spec.name} {verb}未完成",
                body=failed.message + "\n\n可以打开对应模型的「查看日志」了解详情，然后重试。",
                confirm_text="知道了",
                cancel_text=None,
                tone="primary",
                eyebrow="操作提示",
                eyebrow_color=DANGER if failed.action == "start" else WARNING,
            )
            self._center(dialog)
            dialog.exec()
        elif results:
            last = results[-1]
            if last.action == "start" and last.ok:
                spec = self.registry.by_id(last.model_id)
                if len(results) == 2 and results[0].ok:
                    self.toast.show_message(f"已切换到 {spec.name}，服务在线", "success")
                else:
                    self.toast.show_message(f"{spec.name} 已启动，服务在线", "success")
            elif all(r.action == "stop" and r.ok for r in results):
                if len(results) == 1:
                    spec = self.registry.by_id(results[0].model_id)
                    self.toast.show_message(f"{spec.name} 已停止，资源已释放", "success")
                else:
                    self.toast.show_message("所有模型已停止，资源已释放", "success")
        if worker is not None:
            worker.deleteLater()

    def _copy_api(self, model_id: str) -> None:
        spec = self.registry.by_id(model_id)
        clipboard = QApplication.clipboard()
        if clipboard is not None:
            clipboard.setText(spec.api_url)
        self.toast.show_message(f"已复制接口地址  {spec.api_url}", "info")

    def _open_logs(self, model_id: str) -> None:
        spec = self.registry.by_id(model_id)
        dialog = LogDialog(spec.name, spec.log_file, self.backend.activity_log, self)
        self._center(dialog)
        dialog.exec()

    def _center(self, dialog: QWidget) -> None:
        if not isinstance(dialog, LogDialog):
            dialog.adjustSize()
        center = self.frameGeometry().center()
        dialog.move(center.x() - dialog.width() // 2, center.y() - dialog.height() // 2)

    # --------------------------------------------------------------- lifecycle
    def resizeEvent(self, event) -> None:  # noqa: N802, ANN001
        super().resizeEvent(event)
        if hasattr(self, "toast"):
            self.toast.reposition()

    def showEvent(self, event) -> None:  # noqa: N802, ANN001
        super().showEvent(event)
        if sys.platform == "win32":
            try:
                hwnd = int(self.winId())
                dwmapi = ctypes.windll.dwmapi
                enabled = ctypes.c_int(1)
                dwmapi.DwmSetWindowAttribute(hwnd, 20, ctypes.byref(enabled), ctypes.sizeof(enabled))
                # CAPTION_COLOR uses COLORREF (0x00BBGGRR), matching the deep navy chrome.
                caption = ctypes.c_uint(0x0020110D)
                dwmapi.DwmSetWindowAttribute(hwnd, 35, ctypes.byref(caption), ctypes.sizeof(caption))
            except Exception:
                pass

    def closeEvent(self, event: QCloseEvent) -> None:  # noqa: N802
        if self._action_worker is not None and self._action_worker.isRunning():
            event.ignore()
            self.toast.show_message("请等待当前模型操作完成后再关闭", "warning")
            return
        self._anim_timer.stop()
        if self._monitor is not None:
            self._monitor.stop()
            self._monitor.wait(5000)
        event.accept()
