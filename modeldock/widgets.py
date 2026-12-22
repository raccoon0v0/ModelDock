"""Custom painted widgets used by the ModelDock window."""

from __future__ import annotations

from PySide6.QtCore import QPointF, QRectF, QSize, Qt, Signal
from PySide6.QtGui import (
    QColor,
    QFont,
    QFontMetrics,
    QLinearGradient,
    QPainter,
    QPainterPath,
    QPen,
)
from PySide6.QtWidgets import (
    QFrame,
    QGridLayout,
    QHBoxLayout,
    QLabel,
    QPushButton,
    QSizePolicy,
    QVBoxLayout,
    QWidget,
)

from .backend import ModelSpec
from .theme import (
    BORDER,
    DANGER,
    SURFACE,
    SURFACE_RAISED,
    SURFACE_SOFT,
    TEXT,
    TEXT_DIM,
    TEXT_MUTED,
    TEXT_SOFT,
    rgba,
)


class BrandMark(QWidget):
    """Small gradient tile with a stylized stack of model layers."""

    def __init__(self, parent: QWidget | None = None, size: int = 48) -> None:
        super().__init__(parent)
        self._size = size
        self.setFixedSize(size, size)

    def paintEvent(self, event) -> None:  # noqa: N802
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        rect = QRectF(0.5, 0.5, self._size - 1, self._size - 1)
        gradient = QLinearGradient(0, 0, self._size, self._size)
        gradient.setColorAt(0.0, QColor("#5EEAD4"))
        gradient.setColorAt(0.55, QColor("#2DD4BF"))
        gradient.setColorAt(1.0, QColor("#38BDF8"))
        p.setPen(Qt.PenStyle.NoPen)
        p.setBrush(gradient)
        p.drawRoundedRect(rect, self._size * 0.29, self._size * 0.29)

        # Three stacked tiles: the top one is wide, the bottom two form a pair.
        ink = QColor("#06212C")
        p.setBrush(ink)
        s = self._size / 48.0
        p.drawRoundedRect(QRectF(10 * s, 11 * s, 28 * s, 8 * s), 3.2 * s, 3.2 * s)
        p.drawRoundedRect(QRectF(10 * s, 23 * s, 12 * s, 13 * s), 3.2 * s, 3.2 * s)
        p.setBrush(QColor(6, 33, 44, 145))
        p.drawRoundedRect(QRectF(26 * s, 23 * s, 12 * s, 13 * s), 3.2 * s, 3.2 * s)
        p.end()


class ModelBadge(QWidget):
    """Brand-colored square with a compact model monogram."""

    def __init__(self, spec: ModelSpec, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.spec = spec
        self.setFixedSize(64, 64)

    def paintEvent(self, event) -> None:  # noqa: N802
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        rect = QRectF(0.5, 0.5, 63, 63)
        gradient = QLinearGradient(0, 0, 64, 64)
        gradient.setColorAt(0.0, QColor(self.spec.badge_gradient[0]))
        gradient.setColorAt(1.0, QColor(self.spec.badge_gradient[1]))
        p.setPen(Qt.PenStyle.NoPen)
        p.setBrush(gradient)
        p.drawRoundedRect(rect, 17, 17)

        # Soft highlight along the top edge gives the tile a little depth.
        highlight = QLinearGradient(0, 0, 0, 34)
        highlight.setColorAt(0.0, QColor(255, 255, 255, 34))
        highlight.setColorAt(1.0, QColor(255, 255, 255, 0))
        path = QPainterPath()
        path.addRoundedRect(QRectF(1, 1, 62, 32), 16, 16)
        p.setClipPath(path)
        p.fillRect(QRectF(1, 1, 62, 32), highlight)
        p.setClipping(False)

        p.setPen(QColor("#071A24"))
        top_font = QFont("Segoe UI")
        top_font.setBold(True)
        top_font.setPixelSize(21 if len(self.spec.badge_top) <= 3 else 18)
        p.setFont(top_font)
        p.drawText(QRectF(0, 8, 64, 27), Qt.AlignmentFlag.AlignHCenter | Qt.AlignmentFlag.AlignVCenter, self.spec.badge_top)
        bottom_font = QFont("Segoe UI")
        bottom_font.setPixelSize(9)
        bottom_font.setWeight(QFont.Weight.DemiBold)
        p.setFont(bottom_font)
        p.setPen(QColor(7, 26, 36, 190))
        p.drawText(QRectF(0, 34, 64, 17), Qt.AlignmentFlag.AlignHCenter | Qt.AlignmentFlag.AlignVCenter, self.spec.badge_bottom)
        p.end()


class ResourceMeter(QWidget):
    """Caption, right-aligned reading and a softly rounded utilization bar."""

    def __init__(
        self,
        label: str,
        colors: tuple[str, str],
        parent: QWidget | None = None,
    ) -> None:
        super().__init__(parent)
        self._label = label
        self._value = "—"
        self._fraction = 0.0
        self._colors = colors
        self.setMinimumHeight(49)
        self.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Fixed)

    def set_values(self, value: str, fraction: float) -> None:
        fraction = max(0.0, min(1.0, float(fraction)))
        if value == self._value and abs(fraction - self._fraction) < 0.0005:
            return
        self._value = value
        self._fraction = fraction
        self.update()

    def paintEvent(self, event) -> None:  # noqa: N802
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        width = self.width()
        label_font = QFont("Microsoft YaHei UI")
        label_font.setPixelSize(12)
        p.setFont(label_font)
        p.setPen(QColor(TEXT_MUTED))
        p.drawText(QRectF(0, 0, width * 0.55, 20), Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignVCenter, self._label)

        value_font = QFont("Segoe UI")
        value_font.setPixelSize(13)
        value_font.setWeight(QFont.Weight.DemiBold)
        p.setFont(value_font)
        p.setPen(QColor("#E4ECF7"))
        p.drawText(QRectF(0, 0, width, 20), Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter, self._value)

        bar = QRectF(0, 30, width, 8)
        p.setPen(Qt.PenStyle.NoPen)
        p.setBrush(QColor("#1B2940"))
        p.drawRoundedRect(bar, 4, 4)
        if self._fraction > 0.002:
            fill_width = max(8.0, width * self._fraction)
            fill = QRectF(0, 30, min(width, fill_width), 8)
            gradient = QLinearGradient(0, 0, width, 0)
            gradient.setColorAt(0.0, QColor(self._colors[0]))
            gradient.setColorAt(1.0, QColor(self._colors[1]))
            p.setBrush(gradient)
            p.drawRoundedRect(fill, 4, 4)
        p.end()


_PILL_STYLES = {
    "running": ("运行中", "#6EE7B7", "#34D399", 28, 86),
    "stopped": ("已停止", "#9AACC4", "#64748B", 24, 65),
    "starting": ("启动中", "#FCD34D", "#FBBF24", 28, 86),
    "stopping": ("停止中", "#FDBA74", "#FB923C", 28, 86),
    "error": ("操作失败", "#FDA4AF", "#FB7185", 30, 86),
}


class StatusPill(QWidget):
    """Animated state badge: solid dot when running, spinner when busy."""

    def __init__(self, state: str = "stopped", parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self._state = state
        self._phase = 0.0
        self.setFixedHeight(30)
        self.setMinimumWidth(90)
        self.setSizePolicy(QSizePolicy.Policy.Fixed, QSizePolicy.Policy.Fixed)

    def set_state(self, state: str) -> None:
        if state not in _PILL_STYLES:
            state = "stopped"
        if state != self._state:
            self._state = state
            self.updateGeometry()
        self.update()

    def set_phase(self, phase: float) -> None:
        self._phase = phase
        if self._state in {"starting", "stopping"}:
            self.update()

    def sizeHint(self) -> QSize:  # noqa: N802
        label = _PILL_STYLES[self._state][0]
        font = QFont("Microsoft YaHei UI")
        font.setPixelSize(12)
        font.setWeight(QFont.Weight.DemiBold)
        return QSize(QFontMetrics(font).horizontalAdvance(label) + 42, 30)

    def paintEvent(self, event) -> None:  # noqa: N802
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        label, text_color, dot_color, alpha_bg, alpha_border = _PILL_STYLES[self._state]
        rect = QRectF(0.5, 0.5, self.width() - 1, self.height() - 1)
        p.setBrush(QColor(dot_color))
        c = QColor(dot_color)
        c.setAlpha(alpha_bg)
        p.setPen(QPen(c, 1))
        p.setBrush(c)
        p.drawRoundedRect(rect, 15, 15)

        cx, cy = 16.0, self.height() / 2.0
        bright = QColor(dot_color)
        if self._state in {"starting", "stopping"}:
            pen = QPen(bright, 2.1)
            pen.setCapStyle(Qt.PenCapStyle.RoundCap)
            p.setPen(pen)
            p.setBrush(Qt.BrushStyle.NoBrush)
            start = int(-self._phase * 360 * 16)
            p.drawArc(QRectF(cx - 4.5, cy - 4.5, 9, 9), start, -255 * 16)
        else:
            if self._state == "running":
                glow = QColor(dot_color)
                glow.setAlpha(48)
                p.setPen(Qt.PenStyle.NoPen)
                p.setBrush(glow)
                p.drawEllipse(QPointF(cx, cy), 7.0, 7.0)
            p.setPen(Qt.PenStyle.NoPen)
            p.setBrush(bright)
            p.drawEllipse(QPointF(cx, cy), 4.0, 4.0)

        font = QFont("Microsoft YaHei UI")
        font.setPixelSize(12)
        font.setWeight(QFont.Weight.DemiBold)
        p.setFont(font)
        p.setPen(QColor(text_color))
        p.drawText(QRectF(27, 0, self.width() - 33, self.height()), Qt.AlignmentFlag.AlignVCenter | Qt.AlignmentFlag.AlignLeft, label)
        p.end()


class ModelCard(QFrame):
    """One model's complete control surface."""

    startRequested = Signal(str)
    stopRequested = Signal(str)
    logsRequested = Signal(str)
    copyRequested = Signal(str)
    editRequested = Signal(str)
    deleteRequested = Signal(str)

    def __init__(self, spec: ModelSpec, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.spec = spec
        self._visual_state = "stopped"
        self._raw_state = "stopped"
        self.setObjectName("modelCard")
        self.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Expanding)
        self.setMinimumHeight(462)
        self._build()

    def _build(self) -> None:
        main = QVBoxLayout(self)
        main.setContentsMargins(26, 24, 26, 21)
        main.setSpacing(0)

        header = QHBoxLayout()
        header.setSpacing(15)
        header.addWidget(ModelBadge(self.spec), 0, Qt.AlignmentFlag.AlignTop)
        titles = QVBoxLayout()
        titles.setSpacing(5)
        self.title_label = QLabel(self.spec.name)
        self.title_label.setObjectName("cardTitle")
        self.title_label.setWordWrap(True)
        self.subtitle_label = QLabel(self.spec.subtitle)
        self.subtitle_label.setObjectName("cardSubtitle")
        self.subtitle_label.setStyleSheet(f"color: {self.spec.accent};")
        self.subtitle_label.setWordWrap(True)
        titles.addWidget(self.title_label)
        titles.addWidget(self.subtitle_label)
        header.addLayout(titles, 1)
        self.pill = StatusPill("stopped")
        controls = QVBoxLayout()
        controls.setSpacing(3)
        controls.addWidget(self.pill, 0, Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignTop)
        manage_row = QHBoxLayout()
        manage_row.setSpacing(1)
        manage_row.addStretch(1)
        self.edit_button = QPushButton("编辑")
        self.edit_button.setObjectName("ghostButton")
        self.edit_button.setCursor(Qt.CursorShape.PointingHandCursor)
        self.edit_button.setToolTip("编辑模型路径、端口和推理参数")
        self.edit_button.clicked.connect(lambda: self.editRequested.emit(self.spec.id))
        manage_row.addWidget(self.edit_button)
        self.delete_button = QPushButton("移除")
        self.delete_button.setObjectName("ghostButton")
        self.delete_button.setCursor(Qt.CursorShape.PointingHandCursor)
        self.delete_button.setToolTip("从 ModelDock 中移除这个模型的配置（不删除权重文件）")
        self.delete_button.clicked.connect(lambda: self.deleteRequested.emit(self.spec.id))
        manage_row.addWidget(self.delete_button)
        controls.addLayout(manage_row)
        header.addLayout(controls)
        main.addLayout(header)
        main.addSpacing(18)

        self.description = QLabel(self.spec.description)
        self.description.setObjectName("cardDescription")
        self.description.setWordWrap(True)
        self.description.setMinimumHeight(44)
        self.description.setAlignment(Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignTop)
        main.addWidget(self.description)
        main.addSpacing(17)

        metrics = QGridLayout()
        metrics.setContentsMargins(0, 0, 0, 0)
        metrics.setHorizontalSpacing(12)
        metrics.setVerticalSpacing(12)
        for index, (caption, value) in enumerate(self.spec.metrics):
            tile = QFrame()
            tile.setObjectName("metricTile")
            tile.setMinimumHeight(68)
            tile_layout = QVBoxLayout(tile)
            tile_layout.setContentsMargins(13, 9, 12, 10)
            tile_layout.setSpacing(2)
            cap_label = QLabel(caption)
            cap_label.setObjectName("metricCaption")
            val_label = QLabel(value)
            val_label.setObjectName("metricValue")
            val_label.setToolTip(value)
            tile_layout.addWidget(cap_label)
            tile_layout.addWidget(val_label)
            metrics.addWidget(tile, index // 2, index % 2)
        metrics.setColumnStretch(0, 1)
        metrics.setColumnStretch(1, 1)
        main.addLayout(metrics)
        main.addSpacing(17)

        self.runtime_label = QLabel()
        self.runtime_label.setObjectName("runtimeText")
        self.runtime_label.setTextInteractionFlags(Qt.TextInteractionFlag.NoTextInteraction)
        main.addWidget(self.runtime_label)
        main.addStretch(1)
        main.addSpacing(16)

        actions = QHBoxLayout()
        actions.setSpacing(12)
        self.start_button = QPushButton("▶  启动模型")
        self.start_button.setObjectName("primaryButton")
        self.start_button.setCursor(Qt.CursorShape.PointingHandCursor)
        self.start_button.setToolTip("启动 " + self.spec.name)
        self.start_button.clicked.connect(lambda: self.startRequested.emit(self.spec.id))
        self.stop_button = QPushButton("■  停止模型")
        self.stop_button.setObjectName("dangerButton")
        self.stop_button.setCursor(Qt.CursorShape.PointingHandCursor)
        self.stop_button.setToolTip("停止 " + self.spec.name + " 并释放资源")
        self.stop_button.clicked.connect(lambda: self.stopRequested.emit(self.spec.id))
        actions.addWidget(self.start_button, 1)
        actions.addWidget(self.stop_button, 1)
        main.addLayout(actions)
        main.addSpacing(9)

        secondary = QHBoxLayout()
        secondary.setSpacing(2)
        self.hint_label = QLabel()
        self.hint_label.setObjectName("statusHint")
        self.hint_label.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Preferred)
        secondary.addWidget(self.hint_label, 1)
        self.copy_button = QPushButton("复制 API")
        self.copy_button.setObjectName("ghostButton")
        self.copy_button.setCursor(Qt.CursorShape.PointingHandCursor)
        self.copy_button.setToolTip("复制接口地址：" + self.spec.api_url)
        self.copy_button.clicked.connect(lambda: self.copyRequested.emit(self.spec.id))
        self.log_button = QPushButton("查看日志 ↗")
        self.log_button.setObjectName("ghostButton")
        self.log_button.setCursor(Qt.CursorShape.PointingHandCursor)
        self.log_button.setToolTip("打开模型运行日志与管家操作记录")
        self.log_button.clicked.connect(lambda: self.logsRequested.emit(self.spec.id))
        secondary.addWidget(self.copy_button)
        secondary.addSpacing(4)
        secondary.addWidget(self.log_button)
        main.addLayout(secondary)

    def _button_styles(self, visual: str) -> None:
        primary_enabled = visual == "stopped" and self._raw_state == "stopped"
        stop_enabled = (
            self._busy_action is None
            and self._raw_state in {"running", "loading"}
            and visual != "stopping"
        )
        # A retry after a previous error is allowed whenever the daemon is not up.
        if self._busy_action is None and self._raw_state == "stopped":
            primary_enabled = True
        if getattr(self, "_locked", False):
            primary_enabled = False
            stop_enabled = False

        a = self.spec.accent
        if primary_enabled:
            self.start_button.setEnabled(True)
            self.start_button.setStyleSheet(
                f"""
                QPushButton#primaryButton {{
                    background-color: {a};
                    color: #061D24;
                    border: 1px solid rgba(255, 255, 255, 24);
                }}
                QPushButton#primaryButton:hover {{ background-color: {self.spec.accent_hover}; }}
                QPushButton#primaryButton:pressed {{ background-color: {self.spec.accent_pressed}; }}
                """
            )
        else:
            self.start_button.setEnabled(False)
            self.start_button.setStyleSheet(
                """
                QPushButton#primaryButton {
                    background-color: #162238;
                    color: #51637D;
                    border: 1px solid #223149;
                }
                """
            )

        if stop_enabled:
            self.stop_button.setEnabled(True)
            self.stop_button.setStyleSheet(
                """
                QPushButton#dangerButton {
                    background-color: rgba(251, 113, 133, 24);
                    color: #FFB1BD;
                    border: 1px solid rgba(251, 113, 133, 105);
                }
                QPushButton#dangerButton:hover {
                    background-color: rgba(251, 113, 133, 45);
                    color: #FFD0D7;
                    border-color: rgba(251, 113, 133, 160);
                }
                QPushButton#dangerButton:pressed { background-color: rgba(251, 113, 133, 64); }
                """
            )
        else:
            self.stop_button.setEnabled(False)
            self.stop_button.setStyleSheet(
                """
                QPushButton#dangerButton {
                    background-color: #121D30;
                    color: #4D5E78;
                    border: 1px solid #1E2D44;
                }
                """
            )

    def render_state(
        self,
        snapshot: dict,
        resources: dict,
        busy_action: str | None,
        error: str | None,
        locked: bool = False,
    ) -> None:
        """Map backend facts plus UI intent to labels, colors and controls."""
        self._busy_action = busy_action
        self._locked = locked
        self._raw_state = snapshot.get("state", "stopped")
        self._resources = resources
        if busy_action == "start":
            visual = "starting"
        elif busy_action == "stop":
            visual = "stopping"
        elif error and self._raw_state != "running":
            visual = "error"
        elif self._raw_state == "loading":
            visual = "starting"
        else:
            visual = self._raw_state
        self._visual_state = visual
        self.pill.set_state(visual)

        if visual == "running":
            bg = "qlineargradient(x1:0, y1:0, x2:1, y2:1, stop:0 #132339, stop:1 #101C2F)"
            border = rgba(self.spec.accent, 105)
        elif visual == "starting":
            bg = "qlineargradient(x1:0, y1:0, x2:1, y2:1, stop:0 #19243A, stop:1 #111B2C)"
            border = "rgba(251, 191, 36, 80)"
        elif visual == "stopping":
            bg = "#121C2D"
            border = "rgba(251, 146, 60, 74)"
        elif visual == "error":
            bg = "#171B2A"
            border = "rgba(251, 113, 133, 92)"
        else:
            bg = "qlineargradient(x1:0, y1:0, x2:1, y2:1, stop:0 #101A2C, stop:1 #0D1626)"
            border = BORDER
        self.setStyleSheet(f"QFrame#modelCard {{ background: {bg}; border: 1px solid {border}; }}")

        if busy_action == "start":
            self.start_button.setText("启动中…")
            self.stop_button.setText("■  停止模型")
            self.hint_label.setText("正在加载权重并预热，请稍候…")
            self.hint_label.setToolTip("")
            self.hint_label.setStyleSheet("color: #E8B857;")
        elif busy_action == "stop":
            self.start_button.setText("▶  启动模型")
            self.stop_button.setText("停止中…")
            self.hint_label.setText("正在停止服务并释放模型资源…")
            self.hint_label.setToolTip("")
            self.hint_label.setStyleSheet("color: #FDA76B;")
        elif visual == "running":
            self.start_button.setText("▶  启动模型")
            self.stop_button.setText("■  停止模型")
            self.hint_label.setText("服务在线 · 可接收本地请求")
            self.hint_label.setToolTip("")
            self.hint_label.setStyleSheet("color: #6FDDBD;")
        elif visual == "starting":
            self.start_button.setText("启动中…")
            self.stop_button.setText("■  停止模型")
            self.hint_label.setText("检测到后台进程正在加载模型…")
            self.hint_label.setToolTip("")
            self.hint_label.setStyleSheet("color: #E8B857;")
        elif visual == "error":
            self.start_button.setText("▶  重新启动")
            self.stop_button.setText("■  停止模型")
            self.hint_label.setText("上一次操作失败 · 可重试或查看日志")
            self.hint_label.setToolTip(error or "")
            self.hint_label.setStyleSheet("color: #FDA4AF;")
        else:
            self.start_button.setText("▶  启动模型")
            self.stop_button.setText("■  停止模型")
            self.hint_label.setText("已停止 · 不占用模型显存与内存")
            self.hint_label.setToolTip("")
            self.hint_label.setStyleSheet(f"color: {TEXT_MUTED};")

        self.copy_button.setEnabled(True)
        editable = self._raw_state == "stopped" and busy_action is None and not locked
        self.edit_button.setEnabled(editable)
        self.delete_button.setEnabled(editable)
        self.edit_button.setToolTip("编辑模型路径、端口和推理参数" if editable else "请先停止模型，再修改配置")
        self.delete_button.setToolTip("从 ModelDock 中移除配置（不删除权重文件）" if editable else "请先停止模型，再移除配置")
        self._button_styles(visual)
        self._render_runtime(snapshot, resources, visual)

    def _render_runtime(self, snapshot: dict, resources: dict, visual: str) -> None:
        raw = snapshot.get("state", "stopped")
        pid = snapshot.get("pid")
        if raw == "running":
            parts: list[str] = []
            if pid:
                parts.append(f"PID {pid}")
            gpu = resources.get("gpu")
            if gpu:
                parts.append(f"GPU 已用 {gpu['used_mib'] / 1024:.1f} GB")
            rss = snapshot.get("rss_bytes") or 0
            if rss:
                parts.append(f"进程内存 {rss / (1024 ** 3):.1f} GB")
            self.runtime_label.setText("●  " + "   ·   ".join(parts))
            self.runtime_label.setStyleSheet("color: #8BC9BA; font-size: 12px;")
        elif raw == "loading" or pid:
            self.runtime_label.setText(f"◌  PID {pid or '—'}   ·   正在初始化模型…")
            self.runtime_label.setStyleSheet("color: #E8B857; font-size: 12px;")
        else:
            self.runtime_label.setText("○  暂无运行实例   ·   启动后自动监控资源")
            self.runtime_label.setStyleSheet(f"color: {TEXT_DIM}; font-size: 12px;")

    def tick(self, phase: float) -> None:
        self.pill.set_phase(phase)

    def needs_animation(self) -> bool:
        return self._busy_action is not None or self._visual_state in {"starting", "stopping"}
