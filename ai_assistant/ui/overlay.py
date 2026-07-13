"""
浮窗显示模块 v2.0
现代化设计：毛玻璃效果、流畅动画、精致细节
"""

from PyQt6 import QtCore, QtGui, QtWidgets
from ..utils.constants import OVERLAY_SIZE_CM, OVERLAY_WIDTH, OVERLAY_HEIGHT
from .theme import DesignTokens


class ModernOverlay(QtWidgets.QWidget):
    """
    现代化浮窗组件

    特性：
    - 可拖动的置顶浮窗
    - 清晰的轻量界面
    - 流畅的淡入淡出动画
    - 流式内容渲染支持
    """

    content_ready = QtCore.pyqtSignal(str)
    content_chunk = QtCore.pyqtSignal(str)

    def __init__(self, config_manager):
        super().__init__()
        self.config_manager = config_manager

        # UI 组件引用
        self.background_frame = None
        self.title_bar = None
        self.title_label = None
        self.loading_indicator = None
        self.provider_label = None
        self.browser = None

        # 拖动状态
        self._drag_position = None
        self._is_dragging = False

        # 动画组件
        self._opacity_effect = None
        self._fade_animation = None
        self._scale_animation = None

        # 流式渲染状态
        self.streaming_content = ""
        self.is_streaming = False
        self.update_timer = None
        self.pending_chunks = []
        self.last_rendered_length = 0
        self.use_incremental_rendering = True

        # 加载动画
        self.loading_animation = None
        self._loading_dots = 0
        self._pulse_animation = None

        self._build_ui()
        self._setup_animations()
        self._setup_window_flags()

        self.content_ready.connect(self.handle_response, QtCore.Qt.ConnectionType.QueuedConnection)
        self.content_chunk.connect(self.append_chunk, QtCore.Qt.ConnectionType.QueuedConnection)

    def _setup_window_flags(self):
        """设置窗口标志"""
        flags = (
            QtCore.Qt.WindowType.FramelessWindowHint |
            QtCore.Qt.WindowType.Tool |
            QtCore.Qt.WindowType.WindowStaysOnTopHint
        )
        self.setWindowFlags(flags)
        self.setAttribute(QtCore.Qt.WidgetAttribute.WA_TranslucentBackground, True)
        self.setAttribute(QtCore.Qt.WidgetAttribute.WA_StyledBackground, True)
        self.setAttribute(QtCore.Qt.WidgetAttribute.WA_ShowWithoutActivating, True)
        self.setFocusPolicy(QtCore.Qt.FocusPolicy.StrongFocus)

    def _build_ui(self):
        """构建 UI"""
        self.setFixedSize(self._overlay_size())

        main_layout = QtWidgets.QVBoxLayout(self)
        main_layout.setContentsMargins(0, 0, 0, 0)

        # 主背景框架
        self.background_frame = QtWidgets.QFrame(self)
        self._apply_glass_style()

        # 不使用阴影，避免产生明显的边界感
        # 如果需要极轻的阴影可以取消注释
        # shadow = QtWidgets.QGraphicsDropShadowEffect(self)
        # shadow.setBlurRadius(8)
        # shadow.setOffset(0, 2)
        # shadow.setColor(QtGui.QColor(0, 0, 0, 15))
        # self.background_frame.setGraphicsEffect(shadow)

        content_layout = QtWidgets.QVBoxLayout(self.background_frame)
        content_layout.setContentsMargins(0, 0, 0, 0)
        content_layout.setSpacing(0)

        # 紧凑标题栏
        self._build_title_bar(content_layout)

        # 内容区域
        self._build_content_area(content_layout)

        main_layout.addWidget(self.background_frame)

        # 加载动画计时器
        self.loading_animation = QtCore.QTimer()
        self.loading_animation.timeout.connect(self._update_loading_animation)

    def _overlay_size(self) -> QtCore.QSize:
        """Return a compact bottom overlay derived from the current screen."""
        screen = self._target_screen()
        if screen:
            width = int(round(screen.geometry().width() / 4))
            height = int(round(((OVERLAY_SIZE_CM / 10) / 2.54) * screen.logicalDotsPerInchY()))
            return QtCore.QSize(max(120, width), max(60, height))
        return QtCore.QSize(OVERLAY_WIDTH, OVERLAY_HEIGHT)

    def _target_screen(self):
        """Use the screen under the cursor, falling back to the primary screen."""
        return (
            QtGui.QGuiApplication.screenAt(QtGui.QCursor.pos()) or
            QtGui.QGuiApplication.primaryScreen()
        )

    def _apply_glass_style(self):
        """应用清晰、轻量的浮窗样式。"""
        # 透明度：数值越低越透明（范围50-255）
        radius = DesignTokens.radius.OVERLAY

        # 浅色背景和柔和边框
        self.background_frame.setStyleSheet(f"""
            QFrame {{
                background-color: rgb(220, 240, 245);
                border: 1px solid rgba(220, 240, 245, 0.18);
                border-radius: {radius}px;
            }}
        """)

    def _build_title_bar(self, parent_layout):
        """
        构建紧凑标题栏
        只保留必要的拖动区域和关闭按钮
        """
        self.title_bar = QtWidgets.QFrame()
        self.title_bar.setFixedHeight(16)  # Compact handle for the thin bottom bar
        self.title_bar.setCursor(QtCore.Qt.CursorShape.SizeAllCursor)
        self.title_bar.setStyleSheet(f"""
            QFrame {{
                background-color: transparent;
                border: none;
                border-top-left-radius: {DesignTokens.radius.OVERLAY}px;
                border-top-right-radius: {DesignTokens.radius.OVERLAY}px;
            }}
        """)

        title_layout = QtWidgets.QHBoxLayout(self.title_bar)
        title_layout.setContentsMargins(8, 0, 6, 0)
        title_layout.setSpacing(6)

        # 拖动指示点
        drag_indicator = QtWidgets.QLabel("⋮⋮")
        drag_indicator.setStyleSheet("""
            color: rgba(74, 96, 108, 0.18);
            font-size: 10px;
            background: transparent;
        """)
        title_layout.addWidget(drag_indicator)

        # 标题和状态标签
        self.title_label = QtWidgets.QLabel("")
        self.title_label.setStyleSheet("background: transparent;")
        title_layout.addWidget(self.title_label)

        self.provider_label = QtWidgets.QLabel("")
        self.provider_label.setStyleSheet("background: transparent;")
        title_layout.addWidget(self.provider_label)

        title_layout.addStretch()

        # 加载指示器
        self.loading_indicator = QtWidgets.QLabel("")
        self.loading_indicator.setStyleSheet("""
            color: rgba(60, 94, 110, 0.45);
            font-size: 10px;
            background: transparent;
            padding: 2px 6px;
        """)
        self.loading_indicator.hide()
        title_layout.addWidget(self.loading_indicator)

        # 关闭按钮
        close_btn = self._create_window_button("×", "rgba(200, 100, 100, 0.7)")
        close_btn.clicked.connect(self.hide)
        title_layout.addWidget(close_btn)

        parent_layout.addWidget(self.title_bar)

    def _create_window_button(self, text: str, hover_color: str) -> QtWidgets.QPushButton:
        """创建窗口控制按钮 - 默认隐形，悬停显示"""
        btn = QtWidgets.QPushButton(text)
        btn.setFixedSize(14, 14)
        btn.setCursor(QtCore.Qt.CursorShape.PointingHandCursor)
        btn.setStyleSheet(f"""
            QPushButton {{
                background-color: transparent;
                color: rgba(70, 95, 110, 0.22);
                border: none;
                border-radius: 3px;
                font-size: 10px;
                font-weight: bold;
            }}
            QPushButton:hover {{
                background-color: rgba(60, 94, 110, 0.08);
                color: {hover_color};
            }}
        """)
        return btn

    def _build_content_area(self, parent_layout):
        """
        构建内容区域

        使用柔和、对比度充足的正文和代码配色。
        """
        content_container = QtWidgets.QWidget()
        content_layout = QtWidgets.QVBoxLayout(content_container)
        content_layout.setContentsMargins(8, 0, 8, 4)

        # 文本浏览器 - 柔和灰色文字
        self.browser = QtWidgets.QTextBrowser()
        self.browser.document().setDocumentMargin(0)
        self.browser.setOpenExternalLinks(True)
        self.browser.setStyleSheet(f"""
            QTextBrowser {{
                background-color: transparent;
                border: none;
                color: rgba(42, 65, 78, 0.88);
                font-family: {DesignTokens.typography.FONT_FAMILY};
                font-size: {DesignTokens.typography.SIZE_BASE}px;
                line-height: 1.35;
                selection-background-color: rgba(77, 120, 145, 0.22);
                selection-color: rgba(25, 45, 56, 0.95);
            }}
            QTextBrowser code, QTextBrowser pre {{
                background-color: rgba(176, 214, 224, 0.42);
                border-radius: 4px;
                padding: 2px 5px;
                font-family: {DesignTokens.typography.FONT_FAMILY_MONO};
                font-size: {DesignTokens.typography.SIZE_SM}px;
                color: rgba(38, 61, 74, 0.9);
            }}
            QScrollBar:vertical {{
                background: transparent;
                width: 5px;
                margin: 3px 1px;
            }}
            QScrollBar::handle:vertical {{
                background: rgba(72, 100, 114, 0.18);
                border-radius: 2px;
                min-height: 25px;
            }}
            QScrollBar::handle:vertical:hover {{
                background: rgba(72, 100, 114, 0.3);
            }}
            QScrollBar::add-line:vertical,
            QScrollBar::sub-line:vertical {{
                height: 0;
            }}
        """)

        content_layout.addWidget(self.browser)
        parent_layout.addWidget(content_container)

    def _setup_animations(self):
        """设置动画效果"""
        self._opacity_effect = QtWidgets.QGraphicsOpacityEffect(self)
        self._opacity_effect.setOpacity(1.0)
        self.setGraphicsEffect(self._opacity_effect)

        self._fade_animation = QtCore.QPropertyAnimation(self._opacity_effect, b"opacity")
        self._fade_animation.setDuration(250)
        self._fade_animation.setEasingCurve(QtCore.QEasingCurve.Type.OutCubic)

    # ─────────────────────────────────────────────────────────────
    # 公共方法
    # ─────────────────────────────────────────────────────────────

    def update_background_opacity(self):
        """更新背景透明度"""
        self._apply_glass_style()

    def set_provider(self, provider: str):
        """设置当前 AI 服务商"""
        if self.provider_label:
            self.provider_label.setText(provider)

    def set_html(self, html_body: str):
        """
        设置 HTML 内容

        使用清晰的正文、标题和代码配色。
        """
        styled_html = f"""
        <style>
            body {{
                margin: 0;
                padding: 0;
                color: rgba(42, 65, 78, 0.88);
                font-family: {DesignTokens.typography.FONT_FAMILY};
                line-height: 1.35;
            }}
            code {{
                background-color: rgba(176, 214, 224, 0.42);
                padding: 2px 5px;
                border-radius: 3px;
                font-family: {DesignTokens.typography.FONT_FAMILY_MONO};
                font-size: 12px;
                color: rgba(38, 61, 74, 0.9);
            }}
            pre {{
                background-color: rgba(176, 214, 224, 0.36);
                padding: 10px 12px;
                border-radius: 5px;
                overflow-x: auto;
                border: 1px solid rgba(95, 128, 145, 0.18);
            }}
            pre code {{
                background: none;
                padding: 0;
            }}
            a {{
                color: rgba(35, 92, 120, 0.82);
                text-decoration: none;
            }}
            a:hover {{
                color: rgba(26, 78, 105, 0.92);
                text-decoration: underline;
            }}
            h1, h2, h3, h4 {{
                color: rgba(30, 55, 68, 0.94);
                margin-top: 12px;
                margin-bottom: 5px;
                font-weight: 500;
            }}
            h1 {{ font-size: 16px; }}
            h2 {{ font-size: 15px; }}
            h3 {{ font-size: 14px; }}
            p {{
                margin: 5px 0;
            }}
            ul, ol {{
                padding-left: 16px;
                margin: 5px 0;
            }}
            li {{
                margin: 3px 0;
            }}
            blockquote {{
                border-left: 2px solid rgba(72, 112, 132, 0.35);
                margin: 8px 0;
                padding-left: 12px;
                color: rgba(60, 84, 98, 0.82);
            }}
            strong {{
                color: rgba(30, 55, 68, 0.94);
                font-weight: 600;
            }}
            em {{
                color: rgba(54, 78, 92, 0.86);
            }}
        </style>
        {html_body}
        """
        self.browser.setHtml(styled_html)
        self.browser.verticalScrollBar().setValue(0)

    @QtCore.pyqtSlot(str)
    def handle_response(self, html: str):
        """处理 API 响应"""
        self.set_html(html)
        if not self.isVisible():
            self.toggle()

    def toggle(self):
        """切换显示/隐藏"""
        if self.isVisible():
            self._fade_out()
        else:
            # 如果内容为空，显示示例内容以便调试
            if not self.browser.toPlainText().strip():
                self._show_sample_content()
            self._fade_in()

    def _show_sample_content(self):
        """显示示例内容用于调试浮窗效果"""
        sample_md = """
## 浮窗效果预览

这是一段**示例文字**，用于测试浮窗的显示效果。

### 特性说明
- 紧凑的响应浮窗
- 清晰的正文与代码配色
- 支持 Markdown 渲染

### 代码示例
```python
def hello_world():
    print("Hello, World!")
    return True
```

> 提示：按 `Alt+Q` 可以隐藏此浮窗

正常使用时，这里会显示 AI 的响应内容。
"""
        from markdown_it import MarkdownIt
        html = MarkdownIt("commonmark", {"html": True}).render(sample_md)
        self.set_html(html)

    def show_at_position(self):
        """在指定位置显示"""
        if not self.isVisible():
            self._fade_in()

    def show_overlay(self):
        """显示浮窗（兼容性方法）"""
        self.show_at_position()

    def hide_overlay(self):
        """隐藏浮窗（兼容性方法）"""
        self._fade_out()

    # ─────────────────────────────────────────────────────────────
    # 动画方法
    # ─────────────────────────────────────────────────────────────

    def _fade_in(self):
        """淡入显示"""
        screen = self._target_screen()
        if screen:
            size = self._overlay_size()
            self.setFixedSize(size)

            screen_geo = screen.geometry()
            available_geo = screen.availableGeometry()
            x = screen_geo.left() + (screen_geo.width() - size.width()) // 2
            self.move(x, available_geo.bottom() - size.height() + 1)

        if self._opacity_effect:
            self._opacity_effect.setOpacity(0.0)

        self.show()

        if self._fade_animation:
            self._fade_animation.stop()
            self._fade_animation.setStartValue(0.0)
            self._fade_animation.setEndValue(1.0)
            self._fade_animation.start()

    def _fade_out(self):
        """淡出隐藏"""
        if self._fade_animation:
            self._fade_animation.stop()
            self._fade_animation.setStartValue(1.0)
            self._fade_animation.setEndValue(0.0)
            self._fade_animation.finished.connect(self._on_fade_out_finished)
            self._fade_animation.start()
        else:
            self.hide()

    def _on_fade_out_finished(self):
        """淡出完成"""
        self.hide()
        if self._opacity_effect:
            self._opacity_effect.setOpacity(1.0)
        if self._fade_animation:
            try:
                self._fade_animation.finished.disconnect(self._on_fade_out_finished)
            except TypeError:
                pass

    # ─────────────────────────────────────────────────────────────
    # 鼠标事件（拖动）
    # ─────────────────────────────────────────────────────────────

    def mousePressEvent(self, event: QtGui.QMouseEvent):
        if event.button() == QtCore.Qt.MouseButton.LeftButton:
            if self.title_bar and self.title_bar.geometry().contains(event.pos()):
                self._is_dragging = True
                self._drag_position = event.globalPosition().toPoint() - self.frameGeometry().topLeft()
                event.accept()
            else:
                super().mousePressEvent(event)
        else:
            super().mousePressEvent(event)

    def mouseMoveEvent(self, event: QtGui.QMouseEvent):
        if self._is_dragging and self._drag_position is not None:
            self.move(event.globalPosition().toPoint() - self._drag_position)
            event.accept()
        else:
            super().mouseMoveEvent(event)

    def mouseReleaseEvent(self, event: QtGui.QMouseEvent):
        if event.button() == QtCore.Qt.MouseButton.LeftButton:
            self._is_dragging = False
            self._drag_position = None
        super().mouseReleaseEvent(event)

    def wheelEvent(self, event):
        delta = event.angleDelta().y()
        sb = self.browser.verticalScrollBar()
        if delta > 0:
            sb.setValue(sb.value() - sb.singleStep() * 3)
        elif delta < 0:
            sb.setValue(sb.value() + sb.singleStep() * 3)
        event.accept()

    # ─────────────────────────────────────────────────────────────
    # 滚动方法
    # ─────────────────────────────────────────────────────────────

    def scroll_up(self):
        """向上滚动内容"""
        try:
            if self.browser:
                sb = self.browser.verticalScrollBar()
                if sb:
                    sb.setValue(sb.value() - sb.singleStep() * 3)
        except Exception:
            pass  # 静默处理滚动错误

    def scroll_down(self):
        """向下滚动内容"""
        try:
            if self.browser:
                sb = self.browser.verticalScrollBar()
                if sb:
                    sb.setValue(sb.value() + sb.singleStep() * 3)
        except Exception:
            pass  # 静默处理滚动错误

    def _scroll_to_bottom(self):
        """滚动到底部"""
        try:
            if self.browser:
                sb = self.browser.verticalScrollBar()
                if sb:
                    sb.setValue(sb.maximum())
        except Exception:
            pass  # 静默处理滚动错误

    # ─────────────────────────────────────────────────────────────
    # 加载动画
    # ─────────────────────────────────────────────────────────────

    def _update_loading_animation(self):
        """更新加载动画。"""
        self._loading_dots = (self._loading_dots + 1) % 4
        dots = "·" * (self._loading_dots + 1)
        self.loading_indicator.setText(dots)

    def _start_loading_animation(self):
        """开始加载动画"""
        if self.loading_indicator:
            self.loading_indicator.setText("·")
            self.loading_indicator.show()
            self._loading_dots = 0
        if self.loading_animation:
            self.loading_animation.start(350)

    def _stop_loading_animation(self):
        """停止加载动画"""
        if self.loading_animation:
            self.loading_animation.stop()
        if self.loading_indicator:
            self.loading_indicator.hide()

    # ─────────────────────────────────────────────────────────────
    # 流式响应
    # ─────────────────────────────────────────────────────────────

    def start_streaming(self):
        """开始流式响应"""
        self.is_streaming = True
        self.streaming_content = ""
        self.pending_chunks.clear()
        self.last_rendered_length = 0
        self.use_incremental_rendering = True

        if hasattr(self, 'last_rendered_content'):
            delattr(self, 'last_rendered_content')

        if self.update_timer:
            self.update_timer.stop()
        self.update_timer = QtCore.QTimer()
        self.update_timer.setSingleShot(True)
        self.update_timer.timeout.connect(self._process_buffered_chunks)

        self._start_loading_animation()

        # 显示处理中的提示
        self.set_html("""
            <div style='
                display: flex;
                flex-direction: column;
                align-items: center;
                justify-content: center;
                height: 32px;
                text-align: center;
            '>
                <p style='
                    color: rgba(60, 84, 98, 0.55);
                    font-size: 12px;
                    margin: 0;
                '>...</p>
            </div>
        """)

        if not self.isVisible():
            self.show_at_position()

    @QtCore.pyqtSlot(str)
    def append_chunk(self, chunk: str):
        """追加流式内容"""
        if not self.is_streaming:
            return
        self.pending_chunks.append(chunk)
        if not self.update_timer.isActive():
            self.update_timer.start(80)

    def _process_buffered_chunks(self):
        """处理缓冲的内容"""
        if not self.is_streaming or not self.pending_chunks:
            return

        new_content = ''.join(self.pending_chunks)
        self.streaming_content += new_content
        self.pending_chunks.clear()

        content_length = len(self.streaming_content)
        length_diff = content_length - self.last_rendered_length

        should_render = (
            length_diff >= 80 or
            new_content.endswith(('.', '!', '?', '\n', '```')) or
            content_length < 150
        )

        if should_render:
            self._render_content()
            self.last_rendered_length = content_length

    def finish_streaming(self):
        """完成流式响应"""
        self.is_streaming = False
        self._stop_loading_animation()

        if self.update_timer and self.update_timer.isActive():
            self.update_timer.stop()

        if self.pending_chunks:
            self._process_buffered_chunks()

        self._render_content()

    def _render_content(self):
        """渲染内容"""
        try:
            from markdown_it import MarkdownIt
            html = MarkdownIt("commonmark", {"html": True}).render(self.streaming_content)
            self.set_html(html)
            self.last_rendered_content = self.streaming_content
            QtCore.QTimer.singleShot(30, self._scroll_to_bottom)
        except Exception:
            self.browser.setPlainText(self.streaming_content)
            self.use_incremental_rendering = False


# 保持向后兼容
Overlay = ModernOverlay
