"""Native Qt dialogs for configuring models and reading live log tails."""

from __future__ import annotations

import os
import re
import shlex
from pathlib import Path

from PySide6.QtCore import QPoint, Qt, QTimer, QUrl
from PySide6.QtGui import QDesktopServices, QFont, QMouseEvent
from PySide6.QtWidgets import (
    QComboBox,
    QDialog,
    QFileDialog,
    QFrame,
    QGridLayout,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QMessageBox,
    QPlainTextEdit,
    QPushButton,
    QSpinBox,
    QVBoxLayout,
    QWidget,
)

from .backend import ModelBackend, ModelRegistry, ModelSpec, _monogram, _palette
from .theme import ACCENT, DANGER, INFO, SUCCESS, TEXT_DIM, WARNING


def _mono_font(size: int = 10) -> QFont:
    font = QFont("Consolas", size)
    font.setStyleHint(QFont.Monospace)
    return font


class ConfirmDialog(QDialog):
    """Frameless confirmation card matching ModelDock's visual language."""

    def __init__(
        self,
        parent: QWidget | None,
        *,
        title: str,
        body: str,
        confirm_text: str,
        cancel_text: str | None = "取消",
        tone: str = "primary",
        eyebrow: str = "请确认",
        eyebrow_color: str = ACCENT,
    ) -> None:
        super().__init__(parent)
        self._drag_pos: QPoint | None = None
        self.setWindowFlags(Qt.Dialog | Qt.FramelessWindowHint)
        self.setAttribute(Qt.WidgetAttribute.WA_TranslucentBackground, True)
        self.setModal(True)
        self.setObjectName("messageDialog")
        outer = QVBoxLayout(self)
        outer.setContentsMargins(0, 0, 0, 0)
        surface = QFrame()
        surface.setObjectName("messageSurface")
        surface.setStyleSheet(
            "QFrame#messageSurface { background-color: #0E1829; border: 1px solid #2A3B55; border-radius: 18px; }"
        )
        outer.addWidget(surface)
        layout = QVBoxLayout(surface)
        layout.setContentsMargins(28, 24, 28, 24)
        layout.setSpacing(0)
        mark = QLabel(f"●   {eyebrow}")
        mark.setStyleSheet(f"color: {eyebrow_color}; font-size: 13px; font-weight: 700;")
        layout.addWidget(mark, 0, Qt.AlignmentFlag.AlignLeft)
        layout.addSpacing(18)
        heading = QLabel(title)
        heading.setObjectName("dialogTitle")
        heading.setWordWrap(True)
        layout.addWidget(heading)
        layout.addSpacing(10)
        message = QLabel(body)
        message.setObjectName("dialogBody")
        message.setWordWrap(True)
        message.setTextInteractionFlags(Qt.TextInteractionFlag.TextSelectableByMouse)
        layout.addWidget(message)
        layout.addSpacing(22)
        buttons = QHBoxLayout()
        buttons.setSpacing(10)
        buttons.addStretch(1)
        if cancel_text is not None:
            cancel = QPushButton(cancel_text)
            cancel.setObjectName("dialogSecondary")
            cancel.setCursor(Qt.CursorShape.PointingHandCursor)
            cancel.clicked.connect(self.reject)
            buttons.addWidget(cancel)
        accept = QPushButton(confirm_text)
        accept.setObjectName("dialogDanger" if tone == "danger" else "dialogPrimary")
        accept.setCursor(Qt.CursorShape.PointingHandCursor)
        accept.setDefault(True)
        accept.clicked.connect(self.accept)
        buttons.addWidget(accept)
        layout.addLayout(buttons)
        self.setMinimumWidth(470)

    # Frameless dialogs can still be moved by dragging their surface.
    def mousePressEvent(self, event: QMouseEvent) -> None:  # noqa: N802
        if event.button() == Qt.MouseButton.LeftButton:
            self._drag_pos = event.globalPosition().toPoint() - self.frameGeometry().topLeft()
            event.accept()
        else:
            super().mousePressEvent(event)

    def mouseMoveEvent(self, event: QMouseEvent) -> None:  # noqa: N802
        if self._drag_pos is not None and event.buttons() & Qt.MouseButton.LeftButton:
            self.move(event.globalPosition().toPoint() - self._drag_pos)
            event.accept()
        else:
            super().mouseMoveEvent(event)

    def mouseReleaseEvent(self, event: QMouseEvent) -> None:  # noqa: N802
        self._drag_pos = None
        super().mouseReleaseEvent(event)


class ModelDialog(QDialog):
    """Add/edit a llama.cpp model without embedding machine-specific paths."""

    def __init__(self, registry: ModelRegistry, parent: QWidget | None = None, model_id: str | None = None) -> None:
        super().__init__(parent)
        self.registry = registry
        self.editing = registry.by_id(model_id) if model_id else None
        self.result_spec: ModelSpec | None = None
        self.setWindowTitle("编辑模型" if self.editing else "添加本地模型")
        self.setModal(True)
        self.setObjectName("modelDialog")
        self.setMinimumWidth(680)
        self.setStyleSheet("QDialog#modelDialog { background: #0B1120; }")

        root = QVBoxLayout(self)
        root.setContentsMargins(28, 24, 28, 24)
        root.setSpacing(14)

        title = QLabel("编辑模型配置" if self.editing else "添加本地模型")
        title.setObjectName("dialogTitle")
        root.addWidget(title)
        subtitle = QLabel("只需填写推理引擎与 GGUF 文件路径；模型权重仍由你保存在任意磁盘位置。")
        subtitle.setObjectName("dialogSubtitle")
        subtitle.setWordWrap(True)
        root.addWidget(subtitle)

        form = QGridLayout()
        form.setHorizontalSpacing(14)
        form.setVerticalSpacing(10)
        form.setColumnMinimumWidth(0, 104)
        form.setColumnStretch(1, 1)
        root.addLayout(form)

        def label(text: str, tip: str = "") -> QLabel:
            widget = QLabel(text)
            widget.setObjectName("fieldLabel")
            if tip:
                widget.setToolTip(tip)
            return widget

        row = 0
        form.addWidget(label("模型名称"), row, 0)
        self.name_edit = QLineEdit()
        self.name_edit.setPlaceholderText("例如：Qwen3 8B · 本地")
        form.addWidget(self.name_edit, row, 1)

        row += 1
        form.addWidget(label("简介标签"), row, 0)
        self.subtitle_edit = QLineEdit()
        self.subtitle_edit.setPlaceholderText("例如：GGUF · 中文对话")
        form.addWidget(self.subtitle_edit, row, 1)

        row += 1
        form.addWidget(label("卡片说明"), row, 0)
        self.desc_edit = QLineEdit()
        self.desc_edit.setPlaceholderText("一句话描述这个模型适合做什么（可留空）")
        form.addWidget(self.desc_edit, row, 1)

        row += 1
        form.addWidget(label("推理引擎"), row, 0)
        self.engine_edit = QLineEdit()
        self.engine_edit.setPlaceholderText(r"选择或填写 llama-server.exe 的完整路径")
        # Put the browse button in a horizontal wrapper without losing stretching.
        engine_row = QHBoxLayout()
        engine_row.setSpacing(8)
        engine_row.addWidget(self.engine_edit, 1)
        self.engine_button = QPushButton("浏览…")
        self.engine_button.setObjectName("secondaryButton")
        self.engine_button.clicked.connect(self._browse_engine)
        engine_row.addWidget(self.engine_button)
        form.addLayout(engine_row, row, 1)

        row += 1
        form.addWidget(label("模型文件"), row, 0)
        self.model_edit = QLineEdit()
        self.model_edit.setPlaceholderText(r"选择或填写 .gguf 模型文件")
        self.model_button = QPushButton("浏览…")
        self.model_button.setObjectName("secondaryButton")
        self.model_button.clicked.connect(self._browse_model)
        model_row = QHBoxLayout()
        model_row.setSpacing(8)
        model_row.addWidget(self.model_edit, 1)
        model_row.addWidget(self.model_button)
        form.addLayout(model_row, row, 1)

        row += 1
        form.addWidget(label("视觉投影（可选）"), row, 0)
        self.mmproj_edit = QLineEdit()
        self.mmproj_edit.setPlaceholderText("纯文本模型留空；多模态模型选择 mmproj 文件")
        self.mmproj_button = QPushButton("浏览…")
        self.mmproj_button.setObjectName("secondaryButton")
        self.mmproj_button.clicked.connect(self._browse_mmproj)
        mmproj_row = QHBoxLayout()
        mmproj_row.setSpacing(8)
        mmproj_row.addWidget(self.mmproj_edit, 1)
        mmproj_row.addWidget(self.mmproj_button)
        form.addLayout(mmproj_row, row, 1)

        row += 1
        form.addWidget(label("服务参数"), row, 0)
        params = QHBoxLayout()
        params.setSpacing(8)
        self.port_spin = QSpinBox()
        self.port_spin.setRange(1024, 65535)
        self.port_spin.setPrefix("端口 ")
        self.port_spin.setMinimumWidth(132)
        self.port_spin.setButtonSymbols(QSpinBox.NoButtons)
        params.addWidget(self.port_spin)

        self.ctx_spin = QSpinBox()
        self.ctx_spin.setRange(256, 2_097_152)
        self.ctx_spin.setSingleStep(1024)
        self.ctx_spin.setPrefix("上下文 ")
        self.ctx_spin.setSuffix(" tokens")
        self.ctx_spin.setMinimumWidth(205)
        self.ctx_spin.setButtonSymbols(QSpinBox.NoButtons)
        params.addWidget(self.ctx_spin)

        self.gpu_combo = QComboBox()
        self.gpu_combo.setEditable(True)
        self.gpu_combo.addItems(["auto", "0", "9", "20", "32", "99"])
        self.gpu_combo.setToolTip("传给 llama-server 的 --gpu-layers 值。auto 由引擎自动决定，0 为纯 CPU，其他数字为卸载到 GPU 的层数。")
        self.gpu_combo.setMinimumWidth(145)
        self.gpu_combo.lineEdit().setPlaceholderText("GPU 层数")
        params.addWidget(self.gpu_combo)
        form.addLayout(params, row, 1)

        row += 1
        form.addWidget(label("模型别名"), row, 0)
        self.alias_edit = QLineEdit()
        self.alias_edit.setPlaceholderText("API 中的 model 名称，如 qwen3-8b；留空自动生成")
        form.addWidget(self.alias_edit, row, 1)

        row += 1
        form.addWidget(label("附加参数"), row, 0)
        self.args_edit = QLineEdit()
        self.args_edit.setPlaceholderText("可选，例如：--no-mmap --temp 0.7 --reasoning-budget 0")
        form.addWidget(self.args_edit, row, 1)

        self.error_label = QLabel("")
        self.error_label.setObjectName("formError")
        self.error_label.setWordWrap(True)
        self.error_label.hide()
        root.addWidget(self.error_label)

        footer = QHBoxLayout()
        footer.setSpacing(10)
        hint = QLabel("服务固定仅监听 127.0.0.1。修改配置后，请在主界面重新启动该模型。")
        hint.setObjectName("hintLabel")
        hint.setWordWrap(True)
        footer.addWidget(hint, 1)
        self.cancel_button = QPushButton("取消")
        self.cancel_button.setObjectName("secondaryButton")
        self.cancel_button.clicked.connect(self.reject)
        footer.addWidget(self.cancel_button)
        self.save_button = QPushButton("保存配置")
        self.save_button.setObjectName("primaryButton")
        self.save_button.setDefault(True)
        self.save_button.clicked.connect(self._save)
        footer.addWidget(self.save_button)
        root.addLayout(footer)

        if self.editing:
            self._populate(self.editing)
        else:
            self.port_spin.setValue(self._next_port())
            self.ctx_spin.setValue(8192)
            self.gpu_combo.setCurrentText("auto")
        self.name_edit.setFocus()

    # ---------------------------------------------------------------- populate
    def _next_port(self) -> int:
        used = {model.port for model in self.registry.models}
        port = 18434
        while port in used and port < 65535:
            port += 1
        return port

    def _populate(self, spec: ModelSpec) -> None:
        self.name_edit.setText(spec.name)
        self.subtitle_edit.setText(spec.subtitle)
        self.desc_edit.setText(spec.description)
        self.engine_edit.setText(str(spec.executable))
        self.model_edit.setText(str(spec.model_path))
        self.mmproj_edit.setText(str(spec.mmproj_path) if spec.mmproj_path else "")
        self.port_spin.setValue(spec.port)
        self.ctx_spin.setValue(spec.ctx_size)
        self.gpu_combo.setCurrentText(spec.gpu_layers)
        self.alias_edit.setText(spec.api_model)
        self.args_edit.setText(subprocess_list2cmdline(spec.extra_args))

    # ------------------------------------------------------------------ browse
    def _start_dir(self, current: str) -> str:
        try:
            path = Path(os.path.expandvars(os.path.expanduser(current.strip())))
            if path.is_file():
                return str(path.parent)
            if path.is_dir():
                return str(path)
        except OSError:
            pass
        return str(self.registry.runtime_dir)

    def _browse_engine(self) -> None:
        path, _ = QFileDialog.getOpenFileName(self, "选择 llama-server 可执行文件", self._start_dir(self.engine_edit.text()), "llama-server (llama-server.exe);;可执行文件 (*.exe);;所有文件 (*)")
        if path:
            self.engine_edit.setText(os.path.normpath(path))

    def _browse_model(self) -> None:
        path, _ = QFileDialog.getOpenFileName(self, "选择 GGUF 模型文件", self._start_dir(self.model_edit.text()), "GGUF 模型 (*.gguf *.gguf.part);;所有文件 (*)")
        if path:
            self.model_edit.setText(os.path.normpath(path))
            stem = Path(path).name
            if stem.lower().endswith(".gguf"):
                stem = stem[:-5]
            elif stem.lower().endswith(".gguf.part"):
                stem = stem[:-10]
            suggested = re.sub(r"[^A-Za-z0-9._:/-]+", "-", stem.lower()).strip("-")[:48]
            if not self.alias_edit.text().strip():
                self.alias_edit.setText(suggested or "local-model")

    def _browse_mmproj(self) -> None:
        path, _ = QFileDialog.getOpenFileName(self, "选择视觉投影文件", self._start_dir(self.mmproj_edit.text()), "GGUF 投影 (*.gguf);;所有文件 (*)")
        if path:
            self.mmproj_edit.setText(os.path.normpath(path))

    # -------------------------------------------------------------------- save
    def _error(self, message: str) -> None:
        self.error_label.setText(message)
        self.error_label.show()
        self.adjustSize()

    def _absolute(self, text: str) -> Path | None:
        value = os.path.expandvars(os.path.expanduser(text.strip()))
        if not value:
            return None
        return Path(value).expanduser().resolve()

    def _save(self) -> None:
        name = self.name_edit.text().strip()
        if not name:
            self._error("请先给模型起一个名称。")
            self.name_edit.setFocus()
            return
        engine = self._absolute(self.engine_edit.text())
        if engine is None or not engine.is_file():
            self._error("找不到推理引擎，请点击「浏览…」选择真实的 llama-server.exe。")
            self.engine_edit.setFocus()
            return
        model_path = self._absolute(self.model_edit.text())
        if model_path is None or not model_path.is_file():
            self._error("找不到模型文件，请点击「浏览…」选择已下载的 GGUF 文件。")
            self.model_edit.setFocus()
            return
        mmproj: Path | None = None
        if self.mmproj_edit.text().strip():
            mmproj = self._absolute(self.mmproj_edit.text())
            if mmproj is None or not mmproj.is_file():
                self._error("视觉投影文件路径不存在；纯文本模型可将此项留空。")
                self.mmproj_edit.setFocus()
                return
        alias = self.alias_edit.text().strip()
        if not alias:
            alias = re.sub(r"[^A-Za-z0-9._:/-]+", "-", model_path.stem.lower()).strip("-")[:64]
            alias = alias or "local-model"
            self.alias_edit.setText(alias)
        try:
            extra_args = tuple(shlex.split(self.args_edit.text(), posix=True))
        except ValueError as exc:
            self._error(f"附加参数引号不匹配：{exc}")
            return
        if any("\x00" in arg or "\n" in arg or "\r" in arg for arg in extra_args):
            self._error("附加参数包含非法控制字符。")
            return
        gpu = self.gpu_combo.currentText().strip() or "auto"
        if gpu.lower() not in {"auto", "all"} and not re.fullmatch(r"-?\d+", gpu):
            self._error("GPU 层数请填写 auto、all 或整数（0 表示纯 CPU）。")
            return

        if self.editing:
            spec = self.editing
            model_id = spec.id
            accent = {
                "accent": spec.accent,
                "accent_hover": spec.accent_hover,
                "accent_pressed": spec.accent_pressed,
                "badge_gradient": spec.badge_gradient,
            }
            badge_top = spec.badge_top or _monogram(name)
            badge_bottom = spec.badge_bottom or "GGUF"
        else:
            model_id = self.registry.next_id(name)
            accent = _palette(len(self.registry.models))
            badge_top = _monogram(name)
            badge_bottom = "GGUF"
        subtitle = self.subtitle_edit.text().strip() or "本地 GGUF 模型"
        description = self.desc_edit.text().strip() or f"{name} · 由本机 llama.cpp 提供服务的 GGUF 模型，数据只在本机处理。"

        spec = ModelSpec(
            id=model_id,
            name=name,
            subtitle=subtitle,
            description=description,
            badge_top=badge_top,
            badge_bottom=badge_bottom,
            accent=accent["accent"],
            accent_hover=accent["accent_hover"],
            accent_pressed=accent["accent_pressed"],
            badge_gradient=(str(accent["badge_gradient"][0]), str(accent["badge_gradient"][1])),
            port=int(self.port_spin.value()),
            api_model=alias,
            executable=engine,
            model_path=model_path,
            mmproj_path=mmproj,
            ctx_size=int(self.ctx_spin.value()),
            gpu_layers=gpu,
            extra_args=extra_args,
            base_dir=self.registry.runtime_dir,
            startup_timeout=180,
        )
        errors = spec.validation_errors(require_files=True)
        if errors:
            self._error("；".join(errors))
            return
        try:
            self.registry.upsert(spec)
        except (OSError, ValueError) as exc:
            self._error(f"保存失败：{exc}")
            return
        self.result_spec = spec
        self.accept()


def subprocess_list2cmdline(args: tuple[str, ...]) -> str:
    """Format arguments for editing; round-trip friendly for ordinary flags."""
    parts: list[str] = []
    for arg in args:
        if not arg or any(ch.isspace() or ch in '"' for ch in arg):
            parts.append('"' + arg.replace("\\", "\\\\").replace('"', '\\"') + '"')
        else:
            parts.append(arg)
    return " ".join(parts)


class LogDialog(QDialog):
    """Tail model output or the backend activity journal with auto refresh."""

    def __init__(self, title: str, log_path: Path, activity_path: Path, parent: QWidget | None = None, refresh_ms: int = 1500) -> None:
        super().__init__(parent)
        self.model_title = title
        self.log_path = Path(log_path)
        self.activity_path = Path(activity_path)
        self.refresh_ms = max(400, int(refresh_ms))
        self.current_tab = "model"
        self._last_text = ""
        self.setWindowTitle(f"运行日志 · {title}")
        self.setModal(True)
        self.resize(780, 520)
        self.setMinimumSize(620, 420)
        self.setObjectName("logDialog")
        self.setStyleSheet("QDialog#logDialog { background: #0B1120; }")

        root = QVBoxLayout(self)
        root.setContentsMargins(24, 20, 24, 20)
        root.setSpacing(10)
        self.dialog_title = QLabel(f"{title}  ·  运行日志")
        self.dialog_title.setObjectName("dialogTitle")
        root.addWidget(self.dialog_title)
        desc = QLabel("查看模型加载、请求处理与运行状态输出")
        desc.setObjectName("dialogSubtitle")
        root.addWidget(desc)
        self.path_label = QLabel("")
        self.path_label.setObjectName("logPath")
        self.path_label.setTextInteractionFlags(Qt.TextSelectableByMouse)
        root.addWidget(self.path_label)

        toolbar = QHBoxLayout()
        toolbar.setSpacing(6)
        self.model_tab = QPushButton("模型日志")
        self.model_tab.setObjectName("logTab")
        self.model_tab.setCheckable(True)
        self.model_tab.setChecked(True)
        self.model_tab.clicked.connect(lambda: self._switch_tab("model"))
        self.activity_tab = QPushButton("管家操作")
        self.activity_tab.setObjectName("logTab")
        self.activity_tab.setCheckable(True)
        self.activity_tab.clicked.connect(lambda: self._switch_tab("activity"))
        toolbar.addWidget(self.model_tab)
        toolbar.addWidget(self.activity_tab)
        toolbar.addStretch(1)
        self.auto_label = QLabel("● 自动刷新")
        self.auto_label.setObjectName("autoLabel")
        toolbar.addWidget(self.auto_label)
        root.addLayout(toolbar)

        self.viewer = QPlainTextEdit()
        self.viewer.setObjectName("logViewer")
        self.viewer.setReadOnly(True)
        self.viewer.setLineWrapMode(QPlainTextEdit.NoWrap)
        self.viewer.setFont(_mono_font(10))
        self.viewer.setPlaceholderText("暂无日志输出。启动模型后，推理引擎的输出会显示在这里。")
        root.addWidget(self.viewer, 1)

        footer = QHBoxLayout()
        footer.setSpacing(10)
        hint = QLabel(f"仅展示文件末尾内容 · 自动刷新间隔 {self.refresh_ms / 1000:g} 秒")
        hint.setObjectName("hintLabel")
        footer.addWidget(hint, 1)
        open_button = QPushButton("打开日志目录")
        open_button.setObjectName("secondaryButton")
        open_button.clicked.connect(self._open_directory)
        footer.addWidget(open_button)
        refresh_button = QPushButton("立即刷新")
        refresh_button.setObjectName("secondaryButton")
        refresh_button.clicked.connect(lambda: self.refresh(force=True))
        footer.addWidget(refresh_button)
        close_button = QPushButton("关闭")
        close_button.setObjectName("primaryButton")
        close_button.clicked.connect(self.accept)
        footer.addWidget(close_button)
        root.addLayout(footer)

        self.timer = QTimer(self)
        self.timer.timeout.connect(self.refresh)
        self.timer.start(self.refresh_ms)
        self._switch_tab("model")

    @property
    def current_path(self) -> Path:
        return self.log_path if self.current_tab == "model" else self.activity_path

    def _switch_tab(self, tab: str) -> None:
        self.current_tab = "activity" if tab == "activity" else "model"
        self.model_tab.setChecked(self.current_tab == "model")
        self.activity_tab.setChecked(self.current_tab == "activity")
        self.path_label.setText(str(self.current_path))
        self._last_text = ""
        self.refresh(force=True)

    def refresh(self, force: bool = False) -> None:
        text = ModelBackend.read_log_tail(self.current_path, max_bytes=160 * 1024, max_lines=900)
        if not text and self.current_tab == "activity":
            text = ""
        if not force and text == self._last_text:
            return
        self._last_text = text
        scroll = self.viewer.verticalScrollBar()
        was_at_bottom = scroll.value() >= scroll.maximum() - 3
        previous = scroll.value()
        self.viewer.setPlainText(text)
        if was_at_bottom or force:
            scroll.setValue(scroll.maximum())
        else:
            scroll.setValue(min(previous, scroll.maximum()))

    def _open_directory(self) -> None:
        directory = self.current_path.parent
        try:
            directory.mkdir(parents=True, exist_ok=True)
            QDesktopServices.openUrl(QUrl.fromLocalFile(str(directory)))
        except OSError as exc:
            QMessageBox.warning(self, "ModelDock", f"无法打开日志目录：{exc}")

    def done(self, result: int) -> None:
        self.timer.stop()
        super().done(result)
