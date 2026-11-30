"""
EverNear — Production-Grade Desktop Application
Layout: Full-window chat | Floating UE5 MetaHuman overlay (right side, draggable)
 
Startup order:
  1. python main.py      — brain server
  2. Audio2Face          — lip sync
  3. UE5 standalone game — MetaHuman window (must match UE5_WINDOW_TITLE)
  4. python app.py       — this file
 
pip install PyQt6 pywin32 requests
"""
 
import sys
import time
import requests
import math
from pathlib import Path
from datetime import datetime
 
from PyQt6.QtWidgets import (
    QApplication, QMainWindow, QWidget, QVBoxLayout, QHBoxLayout,
    QLabel, QPushButton, QTextEdit, QFrame, QSizePolicy, QSizePolicy,
    QGraphicsDropShadowEffect, QScrollArea
)
from PyQt6.QtCore import (
    Qt, QThread, pyqtSignal, QTimer, QRect, QPoint, QSize,
    QPropertyAnimation, QEasingCurve, pyqtProperty, QSequentialAnimationGroup
)
from PyQt6.QtGui import (
    QColor, QPainter, QBrush, QPen, QLinearGradient,
    QFont, QPainterPath, QCursor, QPolygon, QRadialGradient,
    QPixmap, QPalette
)
 
sys.path.insert(0, str(Path(__file__).parent))
from config import PERSON_NAME, BRAIN_HOST, BRAIN_PORT
 
BRAIN_URL = f"http://{BRAIN_HOST}:{BRAIN_PORT}"
 
UE5_WINDOW_TITLE = "evernear_clean"
 
# ── Emotion palette: color, glyph, label ──────────────────────────────────────
EMOTIONS = {
    "neutral":    {"color": "#64748b", "accent": "#94a3b8", "glyph": "○",  "label": "Neutral"},
    "happy":      {"color": "#f59e0b", "accent": "#fcd34d", "glyph": "◉",  "label": "Happy"},
    "laughing":   {"color": "#f59e0b", "accent": "#fde68a", "glyph": "◉",  "label": "Laughing"},
    "sad":        {"color": "#6366f1", "accent": "#818cf8", "glyph": "◌",  "label": "Sad"},
    "nostalgic":  {"color": "#8b5cf6", "accent": "#a78bfa", "glyph": "◎",  "label": "Nostalgic"},
    "thoughtful": {"color": "#06b6d4", "accent": "#22d3ee", "glyph": "◈",  "label": "Thoughtful"},
    "excited":    {"color": "#ef4444", "accent": "#f87171", "glyph": "◆",  "label": "Excited"},
    "warm":       {"color": "#ec4899", "accent": "#f472b6", "glyph": "♥",  "label": "Warm"},
    "surprised":  {"color": "#f97316", "accent": "#fb923c", "glyph": "◐",  "label": "Surprised"},
    "playful":    {"color": "#10b981", "accent": "#34d399", "glyph": "◑",  "label": "Playful"},
}
 
DARK_BG        = "#080c14"
PANEL_BG       = "#0d1321"
CARD_BG        = "#111827"
BORDER_COLOR   = "#1e2d45"
TEXT_PRIMARY   = "#f1f5f9"
TEXT_SECONDARY = "#64748b"
TEXT_MUTED     = "#334155"
ACCENT_PURPLE  = "#6366f1"
ACCENT_BLUE    = "#3b82f6"
 
 
# ══════════════════════════════════════════════════════════════════════════════
# Animated emotion orb — pulsing circle that reacts to emotion & intensity
# ══════════════════════════════════════════════════════════════════════════════
 
class EmotionOrb(QWidget):
    def __init__(self, parent=None):
        super().__init__(parent)
        self.setFixedSize(48, 48)
        self._emotion   = "neutral"
        self._intensity = 0.5
        self._phase     = 0.0
        self._ripple    = 0.0   # 0→1 ripple when emotion changes
 
        self._pulse_timer = QTimer(self)
        self._pulse_timer.timeout.connect(self._tick)
        self._pulse_timer.start(30)
 
    def set_emotion(self, emotion: str, intensity: float = 0.5):
        if emotion != self._emotion:
            self._ripple  = 1.0
        self._emotion   = emotion
        self._intensity = max(0.1, min(1.0, intensity))
        self.update()
 
    def _tick(self):
        self._phase  = (self._phase + 0.06) % (2 * math.pi)
        if self._ripple > 0:
            self._ripple = max(0.0, self._ripple - 0.04)
        self.update()
 
    def paintEvent(self, event):
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        w, h = self.width(), self.height()
        cx, cy = w / 2, h / 2
 
        emo   = EMOTIONS.get(self._emotion, EMOTIONS["neutral"])
        color = QColor(emo["color"])
        accel = QColor(emo["accent"])
 
        # Ripple ring on emotion change
        if self._ripple > 0:
            alpha = int(self._ripple * 160)
            rpen = QPen(QColor(color.red(), color.green(), color.blue(), alpha))
            rpen.setWidth(1)
            p.setPen(rpen)
            p.setBrush(Qt.BrushStyle.NoBrush)
            r = cx * (1.2 + (1 - self._ripple) * 0.8)
            p.drawEllipse(int(cx - r), int(cy - r), int(r * 2), int(r * 2))
 
        # Outer pulsing glow ring
        pulse = 0.5 + 0.5 * math.sin(self._phase)
        glow_r = cx * (0.82 + 0.10 * pulse * self._intensity)
        glow_alpha = int(60 + 60 * pulse * self._intensity)
        gpen = QPen(QColor(color.red(), color.green(), color.blue(), glow_alpha))
        gpen.setWidth(2)
        p.setPen(gpen)
        p.setBrush(Qt.BrushStyle.NoBrush)
        p.drawEllipse(int(cx - glow_r), int(cy - glow_r), int(glow_r * 2), int(glow_r * 2))
 
        # Core filled circle
        core_r = cx * 0.60
        core_color = QColor(color)
        core_color.setAlpha(220)
        p.setPen(Qt.PenStyle.NoPen)
        p.setBrush(QBrush(core_color))
        p.drawEllipse(int(cx - core_r), int(cy - core_r), int(core_r * 2), int(core_r * 2))
 
        # Inner highlight
        hi_r = core_r * 0.45
        hi_color = QColor(accel)
        hi_color.setAlpha(180)
        p.setBrush(QBrush(hi_color))
        p.drawEllipse(int(cx - hi_r - hi_r * 0.15), int(cy - hi_r - hi_r * 0.20),
                      int(hi_r), int(hi_r))
 
        p.end()
 
 
# ══════════════════════════════════════════════════════════════════════════════
# Speaking wave — animated equalizer bars
# ══════════════════════════════════════════════════════════════════════════════
 
class SpeakingWave(QWidget):
    def __init__(self, parent=None):
        super().__init__(parent)
        self.setFixedSize(36, 20)
        self._speaking = False
        self._phases   = [i * 1.1 for i in range(5)]
        self._t = QTimer(self)
        self._t.timeout.connect(self._tick)
        self._t.start(40)
 
    def set_speaking(self, s: bool):
        self._speaking = s
        self.update()
 
    def _tick(self):
        if self._speaking:
            self._phases = [(ph + 0.18 + i * 0.05) for i, ph in enumerate(self._phases)]
            self.update()
 
    def paintEvent(self, event):
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        p.setPen(Qt.PenStyle.NoPen)
        w, h = self.width(), self.height()
        bar_w, gap = 4, 3
        n = 5
        total = n * bar_w + (n - 1) * gap
        x0 = (w - total) // 2
 
        for i in range(n):
            x = x0 + i * (bar_w + gap)
            if self._speaking:
                bh = int(h * 0.25 + h * 0.65 * abs(math.sin(self._phases[i])))
                alpha = 220
            else:
                bh = int(h * 0.22)
                alpha = 60
            by = (h - bh) // 2
            c = QColor(ACCENT_PURPLE)
            c.setAlpha(alpha)
            p.setBrush(QBrush(c))
            p.drawRoundedRect(x, by, bar_w, bh, 2, 2)
        p.end()
 
 
# ══════════════════════════════════════════════════════════════════════════════
# Status indicator dot
# ══════════════════════════════════════════════════════════════════════════════
 
class StatusDot(QWidget):
    def __init__(self, color="#64748b", parent=None):
        super().__init__(parent)
        self.setFixedSize(8, 8)
        self._c = QColor(color)
        self._pulse = False
        self._phase = 0.0
        self._t = QTimer(self)
        self._t.timeout.connect(self._tick)
 
    def set_color(self, c: str, pulse: bool = False):
        self._c = QColor(c)
        self._pulse = pulse
        if pulse:
            self._t.start(40)
        else:
            self._t.stop()
        self.update()
 
    def _tick(self):
        self._phase = (self._phase + 0.12) % (2 * math.pi)
        self.update()
 
    def paintEvent(self, e):
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        w, h = self.width(), self.height()
 
        if self._pulse:
            scale = 0.7 + 0.3 * abs(math.sin(self._phase))
            r = int((w / 2) * scale)
            cx, cy = w // 2, h // 2
            glow = QColor(self._c)
            glow.setAlpha(60)
            p.setBrush(QBrush(glow))
            p.setPen(Qt.PenStyle.NoPen)
            p.drawEllipse(cx - r, cy - r, r * 2, r * 2)
 
        p.setBrush(QBrush(self._c))
        p.setPen(Qt.PenStyle.NoPen)
        p.drawEllipse(1, 1, w - 2, h - 2)
        p.end()
 
 
# ══════════════════════════════════════════════════════════════════════════════
# Chat bubble widget — styled message bubble
# ══════════════════════════════════════════════════════════════════════════════
 
class ChatBubble(QWidget):
    def __init__(self, sender: str, text: str, ts: str,
                 emotion: str = "neutral", parent=None):
        super().__init__(parent)
        self._sender  = sender   # "user" | "avatar" | "system"
        self._text    = text
        self._ts      = ts
        self._emotion = emotion
        self._build()
 
    def _build(self):
        emo  = EMOTIONS.get(self._emotion, EMOTIONS["neutral"])
        main = QHBoxLayout(self)
        main.setContentsMargins(0, 2, 0, 2)
        main.setSpacing(0)
 
        if self._sender == "system":
            lbl = QLabel(f"  {self._text}  ")
            lbl.setAlignment(Qt.AlignmentFlag.AlignCenter)
            lbl.setStyleSheet(f"""
                color: {TEXT_MUTED};
                font-size: 11px;
                font-style: italic;
                padding: 2px 0;
            """)
            main.addStretch()
            main.addWidget(lbl)
            main.addStretch()
            return
 
        bubble_frame = QFrame()
        bubble_frame.setObjectName("bubble")
        bl = QVBoxLayout(bubble_frame)
        bl.setContentsMargins(12, 8, 12, 8)
        bl.setSpacing(4)
 
        if self._sender == "user":
            name_color = TEXT_SECONDARY
            text_color = TEXT_PRIMARY
            bg_color   = "#1e2d3d"
            border_col = "#2a3f5a"
            align      = Qt.AlignmentFlag.AlignRight
            main.addStretch(1)
        else:
            name_color = emo["color"]
            text_color = emo["accent"]
            bg_color   = "#14213a"
            border_col = emo["color"]
            align      = Qt.AlignmentFlag.AlignLeft
 
        # Sender name + time
        meta_row = QHBoxLayout()
        meta_row.setSpacing(6)
        sender_lbl = QLabel(PERSON_NAME if self._sender == "avatar" else "You")
        sender_lbl.setStyleSheet(f"color:{name_color}; font-size:11px; font-weight:600;")
 
        # Emotion pill (avatar only)
        if self._sender == "avatar" and self._emotion != "neutral":
            pill = QLabel(f"  {emo['glyph']} {emo['label']}  ")
            pill.setStyleSheet(f"""
                background: rgba{QColor(emo['color']).getRgb()[:3] + (35,)};
                color: {emo['color']};
                font-size: 10px;
                border-radius: 8px;
                padding: 1px 0;
            """)
            meta_row.addWidget(pill)
 
        ts_lbl = QLabel(self._ts)
        ts_lbl.setStyleSheet(f"color:{TEXT_MUTED}; font-size:10px;")
 
        if self._sender == "user":
            meta_row.addStretch()
            meta_row.addWidget(ts_lbl)
            meta_row.addWidget(sender_lbl)
        else:
            meta_row.addWidget(sender_lbl)
            meta_row.addWidget(ts_lbl)
            meta_row.addStretch()
 
        # Message text
        msg_lbl = QLabel(self._text)
        msg_lbl.setWordWrap(True)
        msg_lbl.setTextInteractionFlags(Qt.TextInteractionFlag.TextSelectableByMouse)
        msg_lbl.setStyleSheet(f"color:{text_color}; font-size:13px; line-height:1.6;")
 
        bl.addLayout(meta_row)
        bl.addWidget(msg_lbl)
 
        bubble_frame.setStyleSheet(f"""
            QFrame#bubble {{
                background: {bg_color};
                border: 1px solid {border_col};
                border-radius: 12px;
            }}
        """)
 
        max_w = 480
        bubble_frame.setMaximumWidth(max_w)
 
        main.addWidget(bubble_frame)
        if self._sender == "user":
            pass
        else:
            main.addStretch(1)
 
 
# ══════════════════════════════════════════════════════════════════════════════
# Scrollable chat feed
# ══════════════════════════════════════════════════════════════════════════════
 
class ChatFeed(QScrollArea):
    def __init__(self, parent=None):
        super().__init__(parent)
        self.setWidgetResizable(True)
        self.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        self.setFrameShape(QFrame.Shape.NoFrame)
        self.setStyleSheet(f"""
            QScrollArea {{ background: transparent; border: none; }}
            QScrollBar:vertical {{
                background: {PANEL_BG}; width: 4px; border-radius: 2px;
            }}
            QScrollBar::handle:vertical {{
                background: {BORDER_COLOR}; border-radius: 2px; min-height: 20px;
            }}
            QScrollBar::add-line:vertical, QScrollBar::sub-line:vertical {{ height: 0; }}
        """)
 
        self._container = QWidget()
        self._container.setStyleSheet("background: transparent;")
        self._layout = QVBoxLayout(self._container)
        self._layout.setContentsMargins(20, 16, 20, 16)
        self._layout.setSpacing(6)
        self._layout.addStretch(1)
        self.setWidget(self._container)
 
    def add_bubble(self, sender: str, text: str, ts: str, emotion: str = "neutral"):
        bubble = ChatBubble(sender, text, ts, emotion)
        self._layout.addWidget(bubble)
        QTimer.singleShot(30, self._scroll_bottom)
 
    def _scroll_bottom(self):
        sb = self.verticalScrollBar()
        sb.setValue(sb.maximum())
 
    def clear_messages(self):
        while self._layout.count() > 1:
            item = self._layout.takeAt(0)
            if item.widget():
                item.widget().deleteLater()
 
 
# ══════════════════════════════════════════════════════════════════════════════
# UE5 embed — reparents UE5 standalone window
# ══════════════════════════════════════════════════════════════════════════════
 
class UEViewportWidget(QWidget):
    embed_success = pyqtSignal()
    embed_failed  = pyqtSignal(str)
 
    def __init__(self, parent=None):
        super().__init__(parent)
        self._hwnd     = None
        self._embedded = False
        self.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Expanding)
        self.setStyleSheet("background-color: #05080f;")
 
    def attempt_embed(self) -> bool:
        hwnd = self._find_window()
        if not hwnd:
            self.embed_failed.emit(f"'{UE5_WINDOW_TITLE}' not found")
            return False
        if self._reparent(hwnd):
            self._hwnd     = hwnd
            self._embedded = True
            self.embed_success.emit()
            return True
        self.embed_failed.emit("win32gui reparent failed")
        return False
 
    def _find_window(self):
        try:
            import win32gui
            result = None
            def cb(h, _):
                nonlocal result
                if win32gui.IsWindowVisible(h):
                    t = win32gui.GetWindowText(h)
                    if UE5_WINDOW_TITLE.lower() in t.lower():
                        result = h
                        return False
                return True
            win32gui.EnumWindows(cb, None)
            return result
        except ImportError:
            return None
        except Exception as e:
            print(f"[Embed] {e}")
            return None
 
    def _reparent(self, hwnd) -> bool:
        try:
            import win32gui, win32con, ctypes
            # Strip ALL decorations
            win32gui.SetWindowLong(hwnd, win32con.GWL_STYLE,
                win32con.WS_VISIBLE | win32con.WS_CHILD | win32con.WS_CLIPSIBLINGS)
            win32gui.SetWindowLong(hwnd, win32con.GWL_EXSTYLE, 0)
            win32gui.SetParent(hwnd, int(self.winId()))
            self._force_fill(hwnd)
            # Aggressive sync every 300ms keeps UE5 filling the panel
            self._sync_timer = QTimer(self)
            self._sync_timer.timeout.connect(lambda: self._force_fill(self._hwnd))
            self._sync_timer.start(300)
            return True
        except Exception as e:
            print(f"[Embed] Reparent error: {e}")
            return False
 
    def _force_fill(self, hwnd=None):
        """Force UE5 to fill this widget with no letterbox."""
        if hwnd is None:
            hwnd = self._hwnd
        if not hwnd:
            return
        try:
            import win32gui, ctypes
            w, h = self.width(), self.height()
            win32gui.MoveWindow(hwnd, 0, 0, w, h, True)
            # SetWindowPos with FRAMECHANGED forces UE5 to ack the new size
            ctypes.windll.user32.SetWindowPos(
                hwnd, 0, 0, 0, w, h,
                0x0004 | 0x0020 | 0x0010  # SWP_NOZORDER|SWP_FRAMECHANGED|SWP_NOACTIVATE
            )
            # WM_SIZE tells UE5 to redraw at new resolution
            ctypes.windll.user32.SendMessageW(hwnd, 0x0005, 0, (h << 16) | w)
        except Exception:
            pass
 
    def resizeEvent(self, event):
        super().resizeEvent(event)
        if self._hwnd and self._embedded:
            self._force_fill()
 
    def paintEvent(self, event):
        if self._embedded:
            return
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        p.fillRect(self.rect(), QColor("#05080f"))
 
        # Draw grid pattern for placeholder
        pen = QPen(QColor(BORDER_COLOR))
        pen.setWidth(1)
        p.setPen(pen)
        for x in range(0, self.width(), 40):
            p.drawLine(x, 0, x, self.height())
        for y in range(0, self.height(), 40):
            p.drawLine(0, y, self.width(), y)
 
        # Center label
        cx, cy = self.width() // 2, self.height() // 2
        p.setPen(QColor(TEXT_MUTED))
        p.setFont(QFont("Segoe UI", 10))
        p.drawText(QRect(cx - 160, cy - 30, 320, 60),
                   Qt.AlignmentFlag.AlignCenter,
                   f"Waiting for MetaHuman\n{UE5_WINDOW_TITLE.strip()}")
        p.end()
 
 
# ══════════════════════════════════════════════════════════════════════════════
# Floating UE panel — draggable, resizable overlay window
# ══════════════════════════════════════════════════════════════════════════════
 
class FloatingUEPanel(QWidget):
    def __init__(self, parent=None):
        super().__init__(parent)
        self.setWindowFlags(Qt.WindowType.FramelessWindowHint | Qt.WindowType.SubWindow)
        self.setAttribute(Qt.WidgetAttribute.WA_StyledBackground, True)
 
        self._drag_pos   = None
        self._resize_pos = None
        self._resize_dir = None
        self._collapsed  = False
        self._orig_h     = 0
        self.HANDLE      = 10
 
        self.setMinimumSize(280, 200)
        self.resize(400, 340)
 
        self._build()
 
        shadow = QGraphicsDropShadowEffect(self)
        shadow.setBlurRadius(24)
        shadow.setOffset(0, 4)
        shadow.setColor(QColor(0, 0, 0, 160))
        self.setGraphicsEffect(shadow)
 
    def _build(self):
        root = QVBoxLayout(self)
        root.setContentsMargins(0, 0, 0, 0)
        root.setSpacing(0)
 
        # Title bar
        self.titlebar = QWidget()
        self.titlebar.setFixedHeight(32)
        self.titlebar.setStyleSheet(f"""
            background: {CARD_BG};
            border-top-left-radius: 12px;
            border-top-right-radius: 12px;
            border-bottom: 1px solid {BORDER_COLOR};
        """)
        tb = QHBoxLayout(self.titlebar)
        tb.setContentsMargins(12, 0, 8, 0)
        tb.setSpacing(6)
 
        # Traffic-light dots
        for col in ("#ef4444", "#f59e0b", "#22c55e"):
            dot = QWidget()
            dot.setFixedSize(10, 10)
            dot.setStyleSheet(f"background:{col}; border-radius:5px;")
            tb.addWidget(dot)
 
        tb.addSpacing(6)
        title_lbl = QLabel("MetaHuman Viewport")
        title_lbl.setStyleSheet(f"color:{TEXT_SECONDARY}; font-size:11px; font-weight:600; letter-spacing:1px;")
        tb.addWidget(title_lbl)
        tb.addStretch()
 
        self.ue5_status = QLabel("● Searching...")
        self.ue5_status.setStyleSheet(f"color:{TEXT_MUTED}; font-size:10px;")
        tb.addWidget(self.ue5_status)
 
        self.collapse_btn = QPushButton("─")
        self.collapse_btn.setFixedSize(22, 22)
        self.collapse_btn.setStyleSheet(f"""
            QPushButton {{
                background: transparent; border: none;
                color: {TEXT_SECONDARY}; font-size: 14px;
            }}
            QPushButton:hover {{ color: {TEXT_PRIMARY}; }}
        """)
        self.collapse_btn.clicked.connect(self._toggle_collapse)
        tb.addWidget(self.collapse_btn)
 
        self.embed_btn = QPushButton("⟳")
        self.embed_btn.setFixedSize(22, 22)
        self.embed_btn.setStyleSheet(f"""
            QPushButton {{
                background: transparent; border: none;
                color: {TEXT_SECONDARY}; font-size: 14px;
            }}
            QPushButton:hover {{ color: {TEXT_PRIMARY}; }}
        """)
        tb.addWidget(self.embed_btn)
 
        root.addWidget(self.titlebar)
 
        # Viewport
        self.viewport_container = QWidget()
        self.viewport_container.setStyleSheet(f"""
            background: #05080f;
            border-bottom-left-radius: 12px;
            border-bottom-right-radius: 12px;
        """)
        vc = QVBoxLayout(self.viewport_container)
        vc.setContentsMargins(0, 0, 0, 0)
 
        self.ue5 = UEViewportWidget()
        self.ue5.embed_success.connect(self._on_embed_ok)
        self.ue5.embed_failed.connect(self._on_embed_fail)
        vc.addWidget(self.ue5)
 
        root.addWidget(self.viewport_container, 1)
 
        self.embed_btn.clicked.connect(self._try_embed)
 
        # Attempt embed on startup
        QTimer.singleShot(2000, self._try_embed)
 
    def _try_embed(self):
        self.ue5_status.setText("● Searching...")
        self.ue5_status.setStyleSheet(f"color:{TEXT_MUTED}; font-size:10px;")
        if not self.ue5.attempt_embed():
            QTimer.singleShot(3000, self._try_embed)
 
    def _on_embed_ok(self):
        self.ue5_status.setText("● Connected")
        self.ue5_status.setStyleSheet("color:#22c55e; font-size:10px;")
 
    def _on_embed_fail(self, reason: str):
        self.ue5_status.setText(f"● Offline")
        self.ue5_status.setStyleSheet("color:#ef4444; font-size:10px;")
 
    def _toggle_collapse(self):
        if not self._collapsed:
            self._orig_h = self.height()
            self.viewport_container.hide()
            self.resize(self.width(), 32)
            self.collapse_btn.setText("□")
            self._collapsed = True
        else:
            self.viewport_container.show()
            self.resize(self.width(), self._orig_h)
            self.collapse_btn.setText("─")
            self._collapsed = False
 
    # ── Drag to move ──────────────────────────────────────────────────────────
    def mousePressEvent(self, e):
        if e.button() == Qt.MouseButton.LeftButton:
            if e.position().y() < 32:
                self._drag_pos = e.globalPosition().toPoint() - self.frameGeometry().topLeft()
            else:
                self._resize_dir = self._get_resize_dir(e.position().toPoint())
                if self._resize_dir:
                    self._resize_pos = e.globalPosition().toPoint()
 
    def mouseMoveEvent(self, e):
        if self._drag_pos and e.buttons() == Qt.MouseButton.LeftButton:
            self.move(e.globalPosition().toPoint() - self._drag_pos)
        elif self._resize_pos and e.buttons() == Qt.MouseButton.LeftButton:
            delta = e.globalPosition().toPoint() - self._resize_pos
            self._resize_pos = e.globalPosition().toPoint()
            geo = self.geometry()
            d = self._resize_dir
            if "r" in d: geo.setRight(geo.right() + delta.x())
            if "b" in d: geo.setBottom(geo.bottom() + delta.y())
            if "l" in d: geo.setLeft(geo.left() + delta.x())
            if "t" in d: geo.setTop(geo.top() + delta.y())
            if geo.width() >= self.minimumWidth() and geo.height() >= self.minimumHeight():
                self.setGeometry(geo)
        else:
            d = self._get_resize_dir(e.position().toPoint())
            cursors = {
                "r":  Qt.CursorShape.SizeHorCursor,  "l": Qt.CursorShape.SizeHorCursor,
                "b":  Qt.CursorShape.SizeVerCursor,  "t": Qt.CursorShape.SizeVerCursor,
                "br": Qt.CursorShape.SizeFDiagCursor,"bl": Qt.CursorShape.SizeBDiagCursor,
                "tr": Qt.CursorShape.SizeBDiagCursor,"tl": Qt.CursorShape.SizeFDiagCursor,
            }
            self.setCursor(QCursor(cursors.get(d, Qt.CursorShape.ArrowCursor)))
 
    def mouseReleaseEvent(self, e):
        self._drag_pos   = None
        self._resize_pos = None
        self._resize_dir = None
 
    def _get_resize_dir(self, pos) -> str:
        H = self.HANDLE
        x, y, w, h = pos.x(), pos.y(), self.width(), self.height()
        d = ""
        if y >= h - H: d += "b"
        if y <= H:     d += "t"
        if x >= w - H: d += "r"
        if x <= H:     d += "l"
        return d
 
    def paintEvent(self, event):
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        path = QPainterPath()
        path.addRoundedRect(0, 0, self.width(), self.height(), 12, 12)
        p.fillPath(path, QColor(CARD_BG))
        pen = QPen(QColor(BORDER_COLOR))
        pen.setWidthF(0.8)
        p.setPen(pen)
        p.drawPath(path)
        p.end()
 
 
# ══════════════════════════════════════════════════════════════════════════════
# Brain poller thread
# ══════════════════════════════════════════════════════════════════════════════
 
class BrainPoller(QThread):
    emotion_updated  = pyqtSignal(str, float)
    speaking_changed = pyqtSignal(bool)
    transcript_in    = pyqtSignal(str, str)   # (sender, text)
    connected        = pyqtSignal()
    disconnected     = pyqtSignal()
 
    def __init__(self):
        super().__init__()
        self._running = True
        self._was_connected = False
        self._last_response = ""
        self._last_user_text = ""
 
    def run(self):
        while self._running:
            try:
                r = requests.get(f"{BRAIN_URL}/ue5/emotion", timeout=1)
                if r.status_code == 200:
                    d = r.json()
                    self.emotion_updated.emit(
                        d.get("emotion", "neutral"),
                        float(d.get("intensity", 0.5))
                    )
                    if not self._was_connected:
                        self._was_connected = True
                        self.connected.emit()
 
                    # Pick up new avatar response text
                    resp = d.get("last_response", "")
                    if resp and resp != self._last_response:
                        self._last_response = resp
                        self.transcript_in.emit("avatar", resp)
 
                    # Pick up new user transcript text
                    user = d.get("last_user_text", "")
                    if user and user != self._last_user_text:
                        self._last_user_text = user
                        self.transcript_in.emit("user", user)
 
                h = requests.get(f"{BRAIN_URL}/health", timeout=1)
                if h.status_code == 200:
                    self.speaking_changed.emit(h.json().get("is_speaking", False))
 
            except Exception:
                if self._was_connected:
                    self._was_connected = False
                    self.disconnected.emit()
            time.sleep(0.4)
 
    def stop(self):
        self._running = False
 
 
# ══════════════════════════════════════════════════════════════════════════════
# Header bar widget
# ══════════════════════════════════════════════════════════════════════════════
 
class HeaderBar(QWidget):
    def __init__(self, parent=None):
        super().__init__(parent)
        self.setFixedHeight(64)
        self.setStyleSheet(f"background: {PANEL_BG}; border-bottom: 1px solid {BORDER_COLOR};")
 
        layout = QHBoxLayout(self)
        layout.setContentsMargins(20, 0, 20, 0)
        layout.setSpacing(12)
 
        # Logo mark
        logo = QLabel("◈")
        logo.setStyleSheet(f"color:{ACCENT_PURPLE}; font-size:22px;")
        layout.addWidget(logo)
 
        # Name + tagline
        title_col = QVBoxLayout()
        title_col.setSpacing(0)
        self.name_lbl = QLabel(PERSON_NAME)
        self.name_lbl.setStyleSheet(f"color:{TEXT_PRIMARY}; font-size:17px; font-weight:700; letter-spacing:0.5px;")
        sub_lbl = QLabel("EverNear · AI Companion")
        sub_lbl.setStyleSheet(f"color:{TEXT_MUTED}; font-size:10px; letter-spacing:1px;")
        title_col.addWidget(self.name_lbl)
        title_col.addWidget(sub_lbl)
        layout.addLayout(title_col)
 
        layout.addStretch()
 
        # Emotion orb + label
        self.orb = EmotionOrb()
        self.emo_lbl = QLabel("Neutral")
        self.emo_lbl.setStyleSheet(f"color:{TEXT_SECONDARY}; font-size:12px; min-width:70px;")
        layout.addWidget(self.orb)
        layout.addWidget(self.emo_lbl)
 
        # Separator
        sep = QFrame()
        sep.setFrameShape(QFrame.Shape.VLine)
        sep.setStyleSheet(f"color:{BORDER_COLOR};")
        sep.setFixedHeight(28)
        layout.addWidget(sep)
 
        # Speaking wave
        self.wave = SpeakingWave()
        self.speaking_lbl = QLabel("Listening")
        self.speaking_lbl.setStyleSheet(f"color:{TEXT_MUTED}; font-size:11px; min-width:55px;")
        layout.addWidget(self.wave)
        layout.addWidget(self.speaking_lbl)
 
        sep2 = QFrame()
        sep2.setFrameShape(QFrame.Shape.VLine)
        sep2.setStyleSheet(f"color:{BORDER_COLOR};")
        sep2.setFixedHeight(28)
        layout.addWidget(sep2)
 
        # Connection status
        self.status_dot = StatusDot()
        self.status_lbl = QLabel("Connecting...")
        self.status_lbl.setStyleSheet(f"color:{TEXT_MUTED}; font-size:11px;")
        layout.addWidget(self.status_dot)
        layout.addWidget(self.status_lbl)
 
    def set_emotion(self, emotion: str, intensity: float):
        emo = EMOTIONS.get(emotion, EMOTIONS["neutral"])
        self.orb.set_emotion(emotion, intensity)
        self.emo_lbl.setText(emo["label"])
        self.emo_lbl.setStyleSheet(f"color:{emo['color']}; font-size:12px; min-width:70px;")
 
    def set_speaking(self, speaking: bool):
        self.wave.set_speaking(speaking)
        if speaking:
            self.speaking_lbl.setText("Speaking")
            self.speaking_lbl.setStyleSheet(f"color:{ACCENT_PURPLE}; font-size:11px; min-width:55px;")
        else:
            self.speaking_lbl.setText("Listening")
            self.speaking_lbl.setStyleSheet(f"color:{TEXT_MUTED}; font-size:11px; min-width:55px;")
 
    def set_connected(self, ok: bool):
        if ok:
            self.status_dot.set_color("#22c55e", pulse=True)
            self.status_lbl.setText("Connected")
            self.status_lbl.setStyleSheet(f"color:#22c55e; font-size:11px;")
        else:
            self.status_dot.set_color("#ef4444", pulse=False)
            self.status_lbl.setText("Disconnected")
            self.status_lbl.setStyleSheet(f"color:#ef4444; font-size:11px;")
 
 
# ══════════════════════════════════════════════════════════════════════════════
# Current response card — shows last avatar utterance with emotion highlight
# ══════════════════════════════════════════════════════════════════════════════
 
class ResponseCard(QWidget):
    def __init__(self, parent=None):
        super().__init__(parent)
        self._emotion = "neutral"
        self._build()
 
    def _build(self):
        layout = QHBoxLayout(self)
        layout.setContentsMargins(20, 10, 20, 10)
        layout.setSpacing(12)
 
        self.accent_bar = QWidget()
        self.accent_bar.setFixedWidth(3)
        self.accent_bar.setFixedHeight(40)
        self.accent_bar.setStyleSheet(f"background:{ACCENT_PURPLE}; border-radius:2px;")
        layout.addWidget(self.accent_bar, 0, Qt.AlignmentFlag.AlignVCenter)
 
        text_col = QVBoxLayout()
        text_col.setSpacing(2)
        self.caption = QLabel("LAST RESPONSE")
        self.caption.setStyleSheet(f"color:{TEXT_MUTED}; font-size:9px; letter-spacing:2px;")
        self.response_lbl = QLabel("—")
        self.response_lbl.setWordWrap(True)
        self.response_lbl.setStyleSheet(f"color:{TEXT_SECONDARY}; font-size:13px; font-style:italic;")
        text_col.addWidget(self.caption)
        text_col.addWidget(self.response_lbl)
        layout.addLayout(text_col, 1)
 
    def set_response(self, text: str, emotion: str = "neutral"):
        self._emotion = emotion
        emo = EMOTIONS.get(emotion, EMOTIONS["neutral"])
        self.response_lbl.setText(f'"{text}"')
        self.response_lbl.setStyleSheet(f"color:{emo['accent']}; font-size:13px; font-style:italic;")
        self.accent_bar.setStyleSheet(f"background:{emo['color']}; border-radius:2px;")
 
    def paintEvent(self, event):
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        p.fillRect(self.rect(), QColor(CARD_BG))
        pen = QPen(QColor(BORDER_COLOR))
        pen.setWidthF(0.8)
        p.setPen(pen)
        p.drawLine(0, 0, self.width(), 0)
        p.end()
 
 
# ══════════════════════════════════════════════════════════════════════════════
# Bottom toolbar — mic, reset, memory, session
# ══════════════════════════════════════════════════════════════════════════════
 
class ToolBar(QWidget):
    mute_toggled  = pyqtSignal(bool)
    reset_clicked = pyqtSignal()
 
    def __init__(self, parent=None):
        super().__init__(parent)
        self.setFixedHeight(52)
        self._muted = False
        self._build()
 
    def _build(self):
        layout = QHBoxLayout(self)
        layout.setContentsMargins(20, 0, 20, 0)
        layout.setSpacing(8)
 
        def mk_btn(icon, tip, fn, danger=False):
            b = QPushButton(icon)
            b.setToolTip(tip)
            b.setFixedSize(36, 36)
            base_bg = "#1a2540"
            hover_bg = "#2a3a60"
            b.setStyleSheet(f"""
                QPushButton {{
                    background: {base_bg};
                    border: 1px solid {BORDER_COLOR};
                    border-radius: 8px;
                    color: {'#ef4444' if danger else TEXT_SECONDARY};
                    font-size: 15px;
                }}
                QPushButton:hover {{
                    background: {hover_bg};
                    color: {TEXT_PRIMARY};
                    border-color: {'#ef4444' if danger else ACCENT_BLUE};
                }}
                QPushButton:pressed {{ background: #374151; }}
            """)
            b.clicked.connect(fn)
            return b
 
        self.mute_btn = mk_btn("🎤", "Toggle microphone", self._toggle_mute)
        layout.addWidget(self.mute_btn)
 
        reset_btn = mk_btn("↺", "Reset conversation", self.reset_clicked.emit, danger=False)
        layout.addWidget(reset_btn)
 
        layout.addStretch()
 
        # Session timer
        timer_icon = QLabel("⏱")
        timer_icon.setStyleSheet(f"color:{TEXT_MUTED}; font-size:13px;")
        layout.addWidget(timer_icon)
 
        self.session_lbl = QLabel("00:00")
        self.session_lbl.setStyleSheet(f"color:{TEXT_SECONDARY}; font-size:12px; font-family:monospace;")
        layout.addWidget(self.session_lbl)
 
        sep = QFrame()
        sep.setFrameShape(QFrame.Shape.VLine)
        sep.setStyleSheet(f"color:{BORDER_COLOR};")
        sep.setFixedHeight(20)
        layout.addWidget(sep)
 
        mem_icon = QLabel("◈")
        mem_icon.setStyleSheet(f"color:{TEXT_MUTED}; font-size:11px;")
        layout.addWidget(mem_icon)
 
        self.mem_lbl = QLabel("Memory: —")
        self.mem_lbl.setStyleSheet(f"color:{TEXT_MUTED}; font-size:11px;")
        layout.addWidget(self.mem_lbl)
 
    def _toggle_mute(self):
        self._muted = not self._muted
        if self._muted:
            self.mute_btn.setText("🔇")
            self.mute_btn.setStyleSheet(self.mute_btn.styleSheet().replace(TEXT_SECONDARY, "#ef4444"))
        else:
            self.mute_btn.setText("🎤")
        self.mute_toggled.emit(self._muted)
 
    def paintEvent(self, event):
        p = QPainter(self)
        p.fillRect(self.rect(), QColor(PANEL_BG))
        pen = QPen(QColor(BORDER_COLOR))
        pen.setWidthF(0.8)
        p.setPen(pen)
        p.drawLine(0, 0, self.width(), 0)
        p.end()
 
 
# ══════════════════════════════════════════════════════════════════════════════
# Main window
# ══════════════════════════════════════════════════════════════════════════════
 
class EverNearApp(QMainWindow):
    def __init__(self):
        super().__init__()
        self._session_start  = datetime.now()
        self._current_emotion = "neutral"
        self._muted           = False
 
        self.setWindowTitle(f"EverNear — {PERSON_NAME}")
        self.setMinimumSize(860, 580)
        self.resize(1160, 740)
        self.setStyleSheet(f"""
            QMainWindow, QWidget {{ background: {DARK_BG}; color: {TEXT_PRIMARY};
                font-family: 'Segoe UI', 'Inter', Arial, sans-serif; font-size: 13px; }}
        """)
 
        self._build_ui()
        self._build_floating_ue()
        self._start_poller()
        self._start_timers()
 
    # ── Build main UI ──────────────────────────────────────────────────────────
    def _build_ui(self):
        root = QWidget()
        self.setCentralWidget(root)
        layout = QVBoxLayout(root)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(0)
 
        # Header
        self.header = HeaderBar()
        layout.addWidget(self.header)
 
        # Chat feed (takes all space)
        self.chat = ChatFeed()
        layout.addWidget(self.chat, 1)
 
        # Last response card
        self.resp_card = ResponseCard()
        layout.addWidget(self.resp_card)
 
        # Toolbar
        self.toolbar = ToolBar()
        self.toolbar.mute_toggled.connect(self._on_mute)
        self.toolbar.reset_clicked.connect(self._reset)
        layout.addWidget(self.toolbar)
 
    # ── Build floating UE panel ────────────────────────────────────────────────
    def _build_floating_ue(self):
        self.ue_panel = FloatingUEPanel(self)   # parent = main window, not centralWidget
        self._reposition_ue_panel()
        self.ue_panel.raise_()
        self.ue_panel.show()
 
    def _reposition_ue_panel(self):
        if not hasattr(self, 'ue_panel'):
            return
        margin = 16
        w = self.width()
        h = self.height()
        panel_w = min(420, max(300, int(w * 0.30)))
        panel_h = min(360, max(220, int(h * 0.46)))
        x = w - panel_w - margin
        y = 64 + margin   # below header
        self.ue_panel.setGeometry(x, y, panel_w, panel_h)
 
    def resizeEvent(self, event):
        super().resizeEvent(event)
        if hasattr(self, 'ue_panel'):
            self._reposition_ue_panel()
 
    # ── Poller ─────────────────────────────────────────────────────────────────
    def _start_poller(self):
        self._poller = BrainPoller()
        self._poller.emotion_updated.connect(self._on_emotion)
        self._poller.speaking_changed.connect(self._on_speaking)
        self._poller.transcript_in.connect(self._on_transcript)
        self._poller.connected.connect(self._on_connected)
        self._poller.disconnected.connect(self._on_disconnected)
        self._poller.start()
 
    def _on_emotion(self, emotion: str, intensity: float):
        self._current_emotion = emotion
        self.header.set_emotion(emotion, intensity)
 
    def _on_speaking(self, speaking: bool):
        self.header.set_speaking(speaking)
 
    def _on_transcript(self, sender: str, text: str):
        ts = datetime.now().strftime("%H:%M")
        self.chat.add_bubble(sender, text, ts, self._current_emotion)
        if sender == "avatar":
            self.resp_card.set_response(text, self._current_emotion)
 
    def _on_connected(self):
        self.header.set_connected(True)
        self._add_system("Brain server connected.")
        self._refresh_memory()
 
    def _on_disconnected(self):
        self.header.set_connected(False)
        self._add_system("Brain server disconnected.")
 
    # ── Controls ───────────────────────────────────────────────────────────────
    def _on_mute(self, muted: bool):
        self._muted = muted
        self._add_system("Microphone muted." if muted else "Microphone active.")
 
    def _reset(self):
        try:
            requests.post(f"{BRAIN_URL}/reset", timeout=2)
        except Exception:
            pass
        self.chat.clear_messages()
        self.resp_card.set_response("—", "neutral")
        self._add_system("Conversation reset.")
 
    def _refresh_memory(self):
        try:
            r = requests.get(f"{BRAIN_URL}/memory/stats", timeout=2)
            if r.status_code == 200:
                total = sum(v for v in r.json().values() if isinstance(v, int) and v > 0)
                self.toolbar.mem_lbl.setText(f"Memory: {total} chunks")
        except Exception:
            pass
 
    def _add_system(self, text: str):
        ts = datetime.now().strftime("%H:%M")
        self.chat.add_bubble("system", text, ts)
 
    # ── Timers ─────────────────────────────────────────────────────────────────
    def _start_timers(self):
        t = QTimer(self)
        t.timeout.connect(self._tick)
        t.start(1000)
 
    def _tick(self):
        e = datetime.now() - self._session_start
        m, s = divmod(int(e.total_seconds()), 60)
        h, m = divmod(m, 60)
        if h:
            self.toolbar.session_lbl.setText(f"{h:02d}:{m:02d}:{s:02d}")
        else:
            self.toolbar.session_lbl.setText(f"{m:02d}:{s:02d}")
 
    def closeEvent(self, event):
        if hasattr(self, '_poller'):
            self._poller.stop()
        event.accept()
 
 
# ══════════════════════════════════════════════════════════════════════════════
# Entry point
# ══════════════════════════════════════════════════════════════════════════════
 
if __name__ == "__main__":
    app = QApplication(sys.argv)
    app.setApplicationName("EverNear")
    app.setStyle("Fusion")
 
    pal = app.palette()
    pal.setColor(QPalette.ColorRole.Window,          QColor(DARK_BG))
    pal.setColor(QPalette.ColorRole.WindowText,      QColor(TEXT_PRIMARY))
    pal.setColor(QPalette.ColorRole.Base,            QColor(PANEL_BG))
    pal.setColor(QPalette.ColorRole.AlternateBase,   QColor(CARD_BG))
    pal.setColor(QPalette.ColorRole.Text,            QColor(TEXT_PRIMARY))
    pal.setColor(QPalette.ColorRole.Button,          QColor(CARD_BG))
    pal.setColor(QPalette.ColorRole.ButtonText,      QColor(TEXT_PRIMARY))
    pal.setColor(QPalette.ColorRole.Highlight,       QColor(ACCENT_PURPLE))
    pal.setColor(QPalette.ColorRole.HighlightedText, QColor(TEXT_PRIMARY))
    app.setPalette(pal)
 
    window = EverNearApp()
    window.show()
    sys.exit(app.exec())

