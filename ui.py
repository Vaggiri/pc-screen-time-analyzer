import sys
from datetime import datetime, timedelta
from PyQt5.QtWidgets import (
    QApplication, QMainWindow, QWidget, QVBoxLayout, QHBoxLayout,
    QLabel, QPushButton, QSystemTrayIcon, QMenu, QAction, QStackedWidget,
    QTableWidget, QTableWidgetItem, QHeaderView, QComboBox, QFrame,
    QGraphicsDropShadowEffect, QSizeGrip, QSplitter, QScrollArea, QSizePolicy,
    QSpacerItem, QGridLayout
)
from PyQt5.QtGui import QIcon, QFont, QColor, QPainter, QBrush, QPen, QLinearGradient, QCursor
from PyQt5.QtCore import Qt, QTimer, pyqtSignal, QPropertyAnimation, QEasingCurve, QRect, QPoint, QSize
from matplotlib.backends.backend_qt5agg import FigureCanvasQTAgg as FigureCanvas
import matplotlib.pyplot as plt
import matplotlib.dates as mdates
from database import (
    get_usage_summary, get_all_apps, get_category, set_category,
    get_productivity_score, get_category_distribution, get_timeline_data
)
import ctypes
from ctypes.wintypes import MSG

# --- DEEP MODERN THEME (Glassmorphism + Pure Black) ---
THEME = {
    "bg_main": "#000000",       # Pure Black
    "bg_secondary": "#0f0f0f",  # Very Dark Gray (for contrast)
    "bg_tertiary": "#1a1a1a",   # Dark Gray
    "accent": "#2563eb",        # Blue 600
    "accent_hover": "#3b82f6",  # Blue 500
    "text_main": "#f8fafc",     # Slate 50
    "text_dim": "#94a3b8",      # Slate 400
    "success": "#22c55e",       # Green 500
    "danger": "#ef4444",        # Red 500
    "border_radius": "16px",
    "border_light": "rgba(255, 255, 255, 0.15)" # Slightly stronger border for black bg
}

STYLESHEET = f"""
QMainWindow {{
    background-color: transparent;
}}
QFrame#MainContainer {{
    background-color: {THEME['bg_main']};
    border-radius: {THEME['border_radius']};
    border: 1px solid {THEME['border_light']};
}}
QLabel {{
    color: {THEME['text_main']};
    font-family: 'Segoe UI', sans-serif;
}}
/* Scrollbar Styling */
QScrollBar:vertical {{
    border: none;
    background: transparent;
    width: 8px;
    margin: 0px;
}}
QScrollBar::handle:vertical {{
    background: {THEME['bg_tertiary']};
    min-height: 20px;
    border-radius: 4px;
}}
QScrollBar::add-line:vertical, QScrollBar::sub-line:vertical {{
    height: 0px;
}}
/* Table Styling */
QTableWidget {{
    background-color: {THEME['bg_secondary']};
    border: 1px solid {THEME['bg_tertiary']};
    border-radius: 8px;
    gridline-color: {THEME['bg_tertiary']};
    color: {THEME['text_main']};
    selection-background-color: {THEME['bg_tertiary']};
}}
QHeaderView::section {{
    background-color: {THEME['bg_main']};
    color: {THEME['text_dim']};
    padding: 8px;
    border: none;
    font-weight: bold;
    text-transform: uppercase;
    font-size: 11px;
}}
QTableWidget::item {{
    padding: 5px;
}}
/* Combo Box */
QComboBox {{
    background-color: {THEME['bg_tertiary']};
    color: {THEME['text_main']};
    border-radius: 4px;
    padding: 4px;
    border: 1px solid {THEME['bg_secondary']};
}}
QComboBox::drop-down {{
    border: none;
}}
"""

class CustomTitleBar(QWidget):
    def __init__(self, parent=None):
        super().__init__(parent)
        self.parent = parent
        self.setFixedHeight(40)
        
        layout = QHBoxLayout()
        layout.setContentsMargins(20, 0, 10, 0) # More padding on left
        
        # Title
        self.title_label = QLabel("ScreenTime Analytics")
        self.title_label.setStyleSheet(f"color: {THEME['text_dim']}; font-weight: 800; font-size: 12px; letter-spacing: 1px;")
        layout.addWidget(self.title_label)
        
        layout.addStretch()

        # Controls
        btn_base = f"""
            QPushButton {{
                background-color: transparent;
                border: none;
                border-radius: 15px;
                font-weight: bold;
                font-size: 14px;
            }}
            QPushButton:hover {{ background-color: {THEME['bg_tertiary']}; }}
        """
        
        self.min_btn = QPushButton("─")
        self.min_btn.setFixedSize(30, 30)
        self.min_btn.setStyleSheet(f"QPushButton {{ color: {THEME['text_dim']}; background: transparent; border: none; font-weight: bold; }} QPushButton:hover {{ color: {THEME['text_main']}; }}")
        self.min_btn.clicked.connect(self.parent.showMinimized)
        layout.addWidget(self.min_btn)

        self.close_btn = QPushButton("✕")
        self.close_btn.setFixedSize(30, 30)
        self.close_btn.setStyleSheet(f"QPushButton {{ color: {THEME['text_dim']}; background: transparent; border: none; font-weight: bold; }} QPushButton:hover {{ color: {THEME['danger']}; }}")
        self.close_btn.clicked.connect(self.hide_to_tray)
        layout.addWidget(self.close_btn)
        
        self.setLayout(layout)

    def hide_to_tray(self):
        self.parent.hide()
        self.parent.tray.showMessage("FlowState Analytics", "Application is minimized to tray.", QSystemTrayIcon.Information, 2000)

    def mousePressEvent(self, event):
        if event.button() == Qt.LeftButton:
            self.parent.old_pos = event.globalPos()

    def mouseMoveEvent(self, event):
        if event.buttons() == Qt.LeftButton:
            delta = QPoint(event.globalPos() - self.parent.old_pos)
            self.parent.move(self.parent.x() + delta.x(), self.parent.y() + delta.y())
            self.parent.old_pos = event.globalPos()

class SidebarButton(QPushButton):
    def __init__(self, text, icon_name=None, parent=None):
        super().__init__(text, parent)
        self.setCheckable(True)
        self.setFixedHeight(45)
        self.setCursor(Qt.PointingHandCursor)
        
        self.default_style = f"""
            QPushButton {{
                background-color: transparent;
                color: {THEME['text_dim']};
                text-align: left;
                padding-left: 20px;
                border: none;
                font-size: 14px;
                border-radius: 8px;
                margin: 0px 10px;
            }}
            QPushButton:hover {{
                background-color: {THEME['bg_secondary']};
                color: {THEME['text_main']};
            }}
        """
        self.checked_style = f"""
            QPushButton {{
                background-color: {THEME['accent']};
                color: white;
                text-align: left;
                padding-left: 20px;
                border: none;
                font-size: 14px;
                font-weight: 600;
                border-radius: 8px;
                margin: 0px 10px;
            }}
        """
        self.setStyleSheet(self.default_style)
        self.toggled.connect(self.on_toggle)

    def on_toggle(self, checked):
        self.setStyleSheet(self.checked_style if checked else self.default_style)

class Sidebar(QWidget):
    page_changed = pyqtSignal(int)

    def __init__(self):
        super().__init__()
        self.setFixedWidth(240)
        self.setStyleSheet(f"background-color: {THEME['bg_main']}; border-right: 1px solid {THEME['bg_secondary']};")
        
        layout = QVBoxLayout()
        layout.setContentsMargins(0, 20, 0, 20)
        layout.setSpacing(8)

        # App Logo / Header area could go here
        
        self.buttons = []
        pages = ["Dashboard", "Analytics", "Timeline", "Focus Mode", "Settings"]
        
        for i, page in enumerate(pages):
            btn = SidebarButton(page)
            btn.clicked.connect(lambda checked, idx=i: self.set_page(idx))
            layout.addWidget(btn)
            self.buttons.append(btn)
            if i == 0: btn.setChecked(True)

        layout.addStretch()
        
        # Version/Footer
        ver = QLabel("v2.0.0 Pro")
        ver.setAlignment(Qt.AlignCenter)
        ver.setStyleSheet(f"color: {THEME['bg_tertiary']}; font-size: 10px;")
        layout.addWidget(ver)

        self.setLayout(layout)

    def set_page(self, index):
        for i, btn in enumerate(self.buttons):
            if i != index:
                btn.blockSignals(True)
                btn.setChecked(False)
                btn.blockSignals(False)
                btn.setStyleSheet(btn.default_style)
        self.page_changed.emit(index)

class StatsCard(QFrame):
    def __init__(self, title, value, color):
        super().__init__()
        self.setStyleSheet(f"""
            QFrame {{
                background-color: {THEME['bg_secondary']};
                border-radius: 12px;
                border: 1px solid {THEME['bg_tertiary']};
            }}
        """)
        self.setFixedSize(220, 100)
        
        layout = QVBoxLayout()
        layout.setAlignment(Qt.AlignCenter)
        
        t_label = QLabel(title.upper())
        t_label.setStyleSheet(f"color: {THEME['text_dim']}; font-size: 11px; font-weight: bold; letter-spacing: 1px;")
        layout.addWidget(t_label)
        
        v_label = QLabel(value)
        v_label.setStyleSheet(f"color: {color}; font-size: 32px; font-weight: bold;")
        layout.addWidget(v_label)
        
        self.setLayout(layout)

class DashboardPage(QWidget):
    def __init__(self):
        super().__init__()
        layout = QVBoxLayout()
        layout.setContentsMargins(40, 40, 40, 40)
        layout.setSpacing(30)
        
        # Header
        header = QLabel("Dashboard")
        header.setStyleSheet(f"font-size: 28px; font-weight: bold; color: {THEME['text_main']};")
        layout.addWidget(header)

        # Stats Row
        stats_layout = QHBoxLayout()
        stats_layout.setSpacing(20)
        self.score_card = StatsCard("Productivity Score", "--", THEME['success'])
        self.time_card = StatsCard("Active Time", "--", THEME['accent'])
        self.apps_card = StatsCard("Apps Tracked", "--", THEME['text_main'])
        
        stats_layout.addWidget(self.score_card)
        stats_layout.addWidget(self.time_card)
        stats_layout.addWidget(self.apps_card)
        stats_layout.addStretch()
        layout.addLayout(stats_layout)

        # Recent Activity Table
        layout.addWidget(QLabel("Top Applications Today"))
        
        self.usage_table = QTableWidget()
        self.usage_table.setColumnCount(2)
        self.usage_table.setHorizontalHeaderLabels(["APPLICATION", "DURATION (MIN)"])
        self.usage_table.horizontalHeader().setSectionResizeMode(QHeaderView.Stretch)
        self.usage_table.verticalHeader().setVisible(False)
        self.usage_table.setShowGrid(False)
        self.usage_table.setFocusPolicy(Qt.NoFocus)
        layout.addWidget(self.usage_table)

        # Refresh
        refresh_btn = QPushButton("Refresh Data")
        refresh_btn.setFixedWidth(120)
        refresh_btn.setCursor(Qt.PointingHandCursor)
        refresh_btn.setStyleSheet(f"""
            QPushButton {{
                background-color: {THEME['bg_tertiary']};
                color: {THEME['text_main']};
                border-radius: 6px;
                padding: 8px;
                font-weight: 600;
            }}
            QPushButton:hover {{ background-color: {THEME['accent']}; }}
        """)
        refresh_btn.clicked.connect(self.refresh_data)
        layout.addWidget(refresh_btn, alignment=Qt.AlignRight)

        self.setLayout(layout)
        self.refresh_data()

    def refresh_data(self):
        score = get_productivity_score()
        # Safe access to children logic or assuming strict layout.
        # findChildren might return many labels. 
        # The card logic in StatsCard adds Title then Value.
        # So value is index 1.
        if self.score_card.findChildren(QLabel):
            self.score_card.findChildren(QLabel)[1].setText(str(score))
        
        data = get_usage_summary()
        if self.apps_card.findChildren(QLabel):
            self.apps_card.findChildren(QLabel)[1].setText(str(len(data)))
        
        total_mins = sum([d[1] for d in data]) // 60
        hours = total_mins // 60
        mins = total_mins % 60
        if self.time_card.findChildren(QLabel):
            self.time_card.findChildren(QLabel)[1].setText(f"{hours}h {mins}m")

        self.usage_table.setRowCount(len(data))
        for i, (app, duration) in enumerate(data):
            mins_val = duration // 60
            self.usage_table.setItem(i, 0, QTableWidgetItem(app))
            self.usage_table.setItem(i, 1, QTableWidgetItem(str(mins_val)))

class AnalyticsPage(QWidget):
    def __init__(self):
        super().__init__()
        # Main Layout inside the Page
        page_layout = QVBoxLayout(self)
        page_layout.setContentsMargins(0, 0, 0, 0)
        
        self.current_days = 1 # Default: Today

        # Scroll Area wrap
        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        scroll.setStyleSheet(f"background-color: transparent; border: none;")
        
        # Content Widget
        content = QWidget()
        content.setStyleSheet(f"background-color: transparent;")
        
        layout = QVBoxLayout(content)
        layout.setContentsMargins(40, 40, 40, 40)
        layout.setSpacing(30)
        
        # Header Row
        header_layout = QHBoxLayout()
        header = QLabel("Analytics")
        header.setStyleSheet(f"font-size: 32px; font-weight: 800; color: {THEME['text_main']}; letter-spacing: -0.5px;")
        header_layout.addWidget(header)
        header_layout.addStretch()
        
        # Time Filters
        self.btn_today = self.create_filter_btn("Today")
        self.btn_week = self.create_filter_btn("Week")
        self.btn_month = self.create_filter_btn("Month")
        
        self.btn_today.clicked.connect(lambda: self.set_range(1, self.btn_today))
        self.btn_week.clicked.connect(lambda: self.set_range(7, self.btn_week))
        self.btn_month.clicked.connect(lambda: self.set_range(30, self.btn_month))
        
        header_layout.addWidget(self.btn_today)
        header_layout.addWidget(self.btn_week)
        header_layout.addWidget(self.btn_month)
        
        layout.addLayout(header_layout)

        # Total Time Card
        self.total_card = QLabel("Total Screen Time: Calculating...")
        self.total_card.setAlignment(Qt.AlignCenter)
        self.total_card.setStyleSheet(f"""
            QLabel {{
                background-color: {THEME['bg_secondary']};
                border: 1px solid {THEME['border_light']};
                border-radius: {THEME['border_radius']};
                color: {THEME['accent']};
                font-size: 24px;
                font-weight: bold;
                padding: 20px;
            }}
        """)
        # Add a shadow effect
        shadow = QGraphicsDropShadowEffect()
        shadow.setBlurRadius(20)
        shadow.setColor(QColor(0, 0, 0, 80))
        shadow.setOffset(0, 4)
        self.total_card.setGraphicsEffect(shadow)
        
        layout.addWidget(self.total_card)

        # Chart 1: Bar Chart
        chart1_container = QFrame()
        chart1_container.setStyleSheet(f"""
            QFrame {{
                background-color: {THEME['bg_secondary']};
                border-radius: {THEME['border_radius']};
                border: 1px solid {THEME['border_light']};
            }}
        """)
        chart1_container.setMinimumHeight(450)
        c1_layout = QVBoxLayout(chart1_container)
        
        self.fig1 = plt.figure(facecolor='#000000') # Pure Black Match
        self.fig1.patch.set_alpha(0.0) # Transparent figure background
        self.canvas1 = FigureCanvas(self.fig1)
        self.canvas1.setStyleSheet("background-color: transparent;")
        c1_layout.addWidget(self.canvas1)
        layout.addWidget(chart1_container)

        # Chart 2: Donut Chart
        chart2_container = QFrame()
        chart2_container.setStyleSheet(f"""
            QFrame {{
                background-color: {THEME['bg_secondary']};
                border-radius: {THEME['border_radius']};
                border: 1px solid {THEME['border_light']};
            }}
        """)
        chart2_container.setMinimumHeight(450)
        c2_layout = QVBoxLayout(chart2_container)
        
        self.fig2 = plt.figure(facecolor='#000000')
        self.fig2.patch.set_alpha(0.0)
        self.canvas2 = FigureCanvas(self.fig2)
        self.canvas2.setStyleSheet("background-color: transparent;")
        c2_layout.addWidget(self.canvas2)
        layout.addWidget(chart2_container)

        scroll.setWidget(content)
        page_layout.addWidget(scroll)
        
        self.set_range(1, self.btn_today) # Init

    def create_filter_btn(self, text):
        btn = QPushButton(text)
        btn.setCursor(Qt.PointingHandCursor)
        btn.setFixedSize(90, 36)
        return btn

    def set_range(self, days, active_btn):
        self.current_days = days
        
        # Update UI styles
        for btn in [self.btn_today, self.btn_week, self.btn_month]:
            if btn == active_btn:
                btn.setStyleSheet(f"background-color: {THEME['accent']}; color: white; border: none; border-radius: 18px; font-weight: bold;")
            else:
                btn.setStyleSheet(f"background-color: {THEME['bg_tertiary']}; color: {THEME['text_dim']}; border: 1px solid {THEME['border_light']}; border-radius: 18px;")
        
        self.refresh_charts()

    def refresh_charts(self):
        # Direct Draw - No Animation
        
        # Data Fetching
        bar_data = get_usage_summary(self.current_days)[:8]
        cat_data = get_category_distribution(self.current_days)
        
        # Calculate Total Time
        total_seconds = sum(d[1] for d in get_usage_summary(self.current_days))
        hours = int(total_seconds // 3600)
        minutes = int((total_seconds % 3600) // 60)
        self.total_card.setText(f"Total Screen Time: {hours}h {minutes}m")
        
        # Apply style settings for matplotlib (Dark & Clean)
        plt.rcParams.update({
            'text.color': THEME['text_dim'],
            'axes.labelcolor': THEME['text_dim'],
            'xtick.color': THEME['text_dim'],
            'ytick.color': THEME['text_dim'],
            'font.family': 'sans-serif',
            'font.size': 10
        })
        
        # --- Bar Chart ---
        self.fig1.clear()
        if bar_data:
            ax1 = self.fig1.add_subplot(111)
            ax1.set_facecolor('#00000000') # Transparent axis bg
            
            # Truncate labels logic
            full_apps = [d[0] for d in bar_data]
            trunc_apps = []
            for app in full_apps:
                if len(app) > 15:
                    trunc_apps.append(app[:12] + "...")
                else:
                    trunc_apps.append(app)

            times = [d[1]/60 for d in bar_data]
            
            bars = ax1.bar(trunc_apps, times, color=THEME['accent'], width=0.6, zorder=3)
            
            ax1.set_title(f"Top Applications (Minutes)", color=THEME['text_main'], pad=20, size=14, weight='bold')
            ax1.set_xticks(range(len(trunc_apps)))
            ax1.set_xticklabels(trunc_apps, rotation=30, ha='right')
            
            # Grid (Fixed Color to avoid CSS crash)
            ax1.grid(True, axis='y', color='#333333', linestyle='--', alpha=0.5, zorder=0)
            
            # Spines
            for spine in ax1.spines.values():
                spine.set_visible(False)
            
            # Manual adjustment instead of tight_layout to prevent warnings and ensure visible labels
            self.fig1.subplots_adjust(bottom=0.3, left=0.1, right=0.95, top=0.9)
            
        self.canvas1.draw()

        # --- Donut Chart ---
        self.fig2.clear()
        if cat_data:
            ax2 = self.fig2.add_subplot(111)
            
            labels = [d[0] for d in cat_data]
            actual_sizes = [d[1] for d in cat_data]
            total_size = sum(actual_sizes)
            
            colors = [THEME['success'], THEME['danger'], '#fbbf24', '#a8a29e'] 
            
            # Calculate percentages for Legend
            legend_labels = []
            for l, s in zip(labels, actual_sizes):
                pct = (s / total_size) * 100
                legend_labels.append(f"{l} - {pct:.1f}%")

            wedges, texts = ax2.pie(
                actual_sizes, 
                colors=colors,
                startangle=90,
                wedgeprops=dict(width=0.4, edgecolor='#1e293b') 
            )
            
            # Legend on the side
            ax2.legend(wedges, legend_labels,
                      title="Distribution",
                      loc="center left",
                      bbox_to_anchor=(0.9, 0, 0.5, 1),
                      frameon=False,
                      labelcolor=THEME['text_main'])
            
            ax2.set_title('Productivity Distribution', color=THEME['text_main'], pad=20, size=14, weight='bold')
            self.fig2.subplots_adjust(left=0.0, bottom=0.1, right=0.7) 
            
        self.canvas2.draw()

class TimelinePage(QWidget):
    def __init__(self):
        super().__init__()
        layout = QVBoxLayout()
        layout.setContentsMargins(40, 40, 40, 40)
        
        header = QLabel("Daily Timeline")
        header.setStyleSheet(f"font-size: 28px; font-weight: bold; color: {THEME['text_main']};")
        layout.addWidget(header)

        container = QFrame()
        container.setStyleSheet(f"background-color: {THEME['bg_secondary']}; border-radius: 12px; border: 1px solid {THEME['bg_tertiary']};")
        c_layout = QVBoxLayout(container)
        
        self.fig = plt.figure(facecolor='#0f172a') # Use Hex or transparent
        self.fig.patch.set_alpha(0.0)
        self.canvas = FigureCanvas(self.fig)
        self.canvas.setStyleSheet("background-color: transparent;")
        c_layout.addWidget(self.canvas)
        layout.addWidget(container)
        
        refresh_btn = QPushButton("Refresh")
        refresh_btn.clicked.connect(self.plot)
        refresh_btn.setStyleSheet(f"color: {THEME['accent']}; border: 1px solid {THEME['accent']}; border-radius: 4px; padding: 6px;")
        layout.addWidget(refresh_btn, alignment=Qt.AlignRight)

        self.setLayout(layout)
        self.plot()

    def plot(self):
        self.fig.clear()
        ax = self.fig.add_subplot(111)
        ax.set_facecolor('#00000000') # Transparent
        
        data = get_timeline_data()
        unique_apps = sorted(list(set([d[0] for d in data])))
        
        processed_data = []
        for app, start_str, duration in data:
            try:
                dt = datetime.strptime(start_str, "%Y-%m-%d %H:%M:%S")
                start_hour = dt.hour + dt.minute/60.0
                dur_hour = duration / 3600.0
                if dur_hour < 0.01: dur_hour = 0.01
                processed_data.append((app, start_hour, dur_hour))
            except: pass

        for i, app in enumerate(unique_apps):
            app_events = [(s, d) for a, s, d in processed_data if a == app]
            ax.broken_barh(app_events, (i * 10, 8), facecolors=THEME['accent'])

        ax.set_ylim(-5, len(unique_apps) * 10 + 5)
        ax.set_xlim(0, 24)
        ax.set_yticks([i * 10 + 4 for i in range(len(unique_apps))])
        ax.set_yticklabels(unique_apps, color=THEME['text_dim'])
        ax.tick_params(colors=THEME['text_dim'])
        ax.spines['top'].set_visible(False)
        ax.spines['right'].set_visible(False)
        ax.spines['left'].set_visible(False)
        ax.spines['bottom'].set_color(THEME['bg_tertiary'])
        ax.grid(True, axis='x', color=THEME['bg_tertiary'], linestyle='--')
        
        # Manual adjustment only
        self.fig.subplots_adjust(left=0.25, bottom=0.1, right=0.95, top=0.9)
        
        self.canvas.draw()

class FocusPage(QWidget):
    def __init__(self):
        super().__init__()
        layout = QVBoxLayout()
        layout.setAlignment(Qt.AlignCenter)
        
        self.timer_label = QLabel("25:00")
        self.timer_label.setStyleSheet(f"font-size: 100px; font-weight: 800; color: {THEME['text_main']};")
        self.timer_label.setAlignment(Qt.AlignCenter)
        layout.addWidget(self.timer_label)
        
        self.status = QLabel("Ready to Focus?")
        self.status.setStyleSheet(f"color: {THEME['accent']}; font-size: 20px; font-weight: 600;")
        self.status.setAlignment(Qt.AlignCenter)
        layout.addWidget(self.status)
        
        self.btn = QPushButton("Start Focus Session")
        self.btn.setFixedSize(220, 60)
        self.btn.setCursor(Qt.PointingHandCursor)
        self.btn.setStyleSheet(f"""
            QPushButton {{
                background-color: {THEME['accent']};
                color: white;
                border-radius: 30px;
                font-size: 18px;
                font-weight: bold;
            }}
            QPushButton:hover {{ background-color: {THEME['accent_hover']}; }}
        """)
        self.btn.clicked.connect(self.toggle)
        layout.addWidget(self.btn, alignment=Qt.AlignCenter)

        self.timer = QTimer()
        self.timer.timeout.connect(self.update)
        self.time_left = 1500
        self.running = False
        
        self.setLayout(layout)
        
    def toggle(self):
        if self.running:
            self.timer.stop()
            self.btn.setText("Resume")
            self.status.setText("Paused")
        else:
            self.timer.start(1000)
            self.btn.setText("Pause")
            self.status.setText("Focusing...")
        self.running = not self.running

    def update(self):
        self.time_left -= 1
        m, s = divmod(self.time_left, 60)
        self.timer_label.setText(f"{m:02}:{s:02}")
        if self.time_left <= 0:
            self.timer.stop()
            self.running = False
            self.time_left = 1500
            self.status.setText("Session Complete!")
            self.btn.setText("Start Again")

class SettingsPage(QWidget):
    cat_changed = pyqtSignal()
    def __init__(self):
        super().__init__()
        layout = QVBoxLayout()
        layout.setContentsMargins(40, 40, 40, 40)
        
        header = QLabel("Categorization")
        header.setStyleSheet(f"font-size: 28px; font-weight: bold; color: {THEME['text_main']};")
        layout.addWidget(header)
        
        self.table = QTableWidget()
        self.table.setColumnCount(2)
        self.table.setHorizontalHeaderLabels(["App Name", "Category"])
        self.table.horizontalHeader().setSectionResizeMode(QHeaderView.Stretch)
        self.table.verticalHeader().setVisible(False)
        layout.addWidget(self.table)
        
        refresh = QPushButton("Load Applications")
        refresh.clicked.connect(self.load)
        refresh.setStyleSheet(f"background-color: {THEME['bg_tertiary']}; color: {THEME['text_main']}; padding: 10px; border-radius: 6px;")
        layout.addWidget(refresh)
        
        self.setLayout(layout)
        self.load()
        
    def load(self):
        apps = get_all_apps()
        self.table.setRowCount(len(apps))
        
        for i, app in enumerate(apps):
            # Column 0: App Name
            item_app = QTableWidgetItem(app)
            item_app.setFlags(Qt.ItemIsEnabled | Qt.ItemIsSelectable)
            self.table.setItem(i, 0, item_app)
            
            # Column 1: Category (Read Only)
            cat = get_category(app)
            item_cat = QTableWidgetItem(cat)
            item_cat.setFlags(Qt.ItemIsEnabled | Qt.ItemIsSelectable)
            
            # Color code based on category
            if cat == "Productive":
                item_cat.setForeground(QColor(THEME['success']))
            elif cat == "Unproductive":
                item_cat.setForeground(QColor(THEME['danger']))
            else:
                item_cat.setForeground(QColor(THEME['text_dim']))
                
            self.table.setItem(i, 1, item_cat)
            
    # def update_cat(self, app, cat):
    #     set_category(app, cat)
    #     self.cat_changed.emit()

class MainWindow(QMainWindow):
    def __init__(self):
        super().__init__()
        self.setWindowFlags(Qt.FramelessWindowHint | Qt.Window)
        self.setAttribute(Qt.WA_Hover)
        self.setAttribute(Qt.WA_TranslucentBackground)
        self.resize(1080, 760)
        self.old_pos = None
        self.init_ui()

    def nativeEvent(self, eventType, message):
        msg = ctypes.wintypes.MSG.from_address(message.__int__())
        if msg.message == 0x0084: # WM_NCHITTEST
            x = msg.lParam & 0xFFFF
            y = msg.lParam >> 16
            global_pos = QPoint(x, y)
            local_pos = self.mapFromGlobal(global_pos)
            
            margin = 10
            w, h = self.width(), self.height()
            
            left = local_pos.x() < margin
            right = local_pos.x() > w - margin
            top = local_pos.y() < margin
            bottom = local_pos.y() > h - margin
            
            if left and top: return True, 13
            if right and top: return True, 14
            if left and bottom: return True, 16
            if right and bottom: return True, 17
            if left: return True, 10
            if right: return True, 11
            if top: return True, 12
            if bottom: return True, 15
            
            if local_pos.y() < 40: # Title bar
                 # Check if buttons are under mouse to avoid hijacking clicks
                 if hasattr(self, 'title_bar'):
                     btns = [self.title_bar.min_btn, self.title_bar.close_btn]
                     for btn in btns:
                         if btn.geometry().contains(self.title_bar.mapFromGlobal(global_pos)):
                             return False, 0
                 return True, 2 # HTCAPTION
                
        return super().nativeEvent(eventType, message)

    def init_ui(self):
        # Container
        self.container = QFrame(self)
        self.container.setObjectName("MainContainer")
        self.container.setStyleSheet(STYLESHEET)
        
        # Shadow
        shadow = QGraphicsDropShadowEffect(self)
        shadow.setBlurRadius(30)
        shadow.setColor(QColor(0, 0, 0, 180))
        shadow.setOffset(0, 0)
        self.container.setGraphicsEffect(shadow)
        
        # Layouts
        self.main_layout = QVBoxLayout(self.container)
        self.main_layout.setContentsMargins(0, 0, 0, 0)
        self.main_layout.setSpacing(0)
        
        self.setCentralWidget(self.container)
        
        # Title Bar
        self.title_bar = CustomTitleBar(self)
        self.main_layout.addWidget(self.title_bar)
        
        # Body (Sidebar + Content)
        body_layout = QHBoxLayout()
        body_layout.setContentsMargins(0, 0, 0, 0)
        body_layout.setSpacing(0)
        
        self.sidebar = Sidebar()
        body_layout.addWidget(self.sidebar)
        
        self.stack = QStackedWidget()
        self.dash = DashboardPage()
        self.analytics = AnalyticsPage()
        self.timeline = TimelinePage()
        self.focus = FocusPage()
        self.settings = SettingsPage()
        
        self.stack.addWidget(self.dash)
        self.stack.addWidget(self.analytics)
        self.stack.addWidget(self.timeline)
        self.stack.addWidget(self.focus)
        self.stack.addWidget(self.settings)
        
        body_layout.addWidget(self.stack)
        self.main_layout.addLayout(body_layout)
        
        # Connections
        self.sidebar.page_changed.connect(self.stack.setCurrentIndex)
        self.settings.cat_changed.connect(self.dash.refresh_data)
        self.settings.cat_changed.connect(self.analytics.refresh_charts)
        
        # Tray setup
        self.tray = QSystemTrayIcon(self)
        self.tray.setIcon(QApplication.style().standardIcon(QApplication.style().SP_ComputerIcon))
        menu = QMenu()
        menu.addAction("Show").triggered.connect(self.showNormal)
        menu.addAction("Exit").triggered.connect(QApplication.instance().quit)
        self.tray.setContextMenu(menu)
        self.tray.show()

def main():
    app = QApplication(sys.argv)
    app.setQuitOnLastWindowClosed(False)
    font = QFont("Segoe UI", 10)
    app.setFont(font)
    
    win = MainWindow()
    
    # Set App Icon
    import os
    icon_path = os.path.join(os.path.dirname(__file__), "assets", "icon.png")
    if os.path.exists(icon_path):
        app_icon = QIcon(icon_path)
        app.setWindowIcon(app_icon)
        win.setWindowIcon(app_icon)
        win.tray.setIcon(app_icon) # Update tray icon too
        
    win.show()
    sys.exit(app.exec_())

if __name__ == "__main__":
    main()
