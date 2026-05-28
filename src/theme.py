class ModernTheme:
    # Colors
    BG_MAIN = "#F3F4F6"
    BG_CARD = "#FFFFFF"
    TEXT_PRIMARY = "#111827"
    TEXT_SECONDARY = "#6B7280"
    BORDER = "#E5E7EB"

    ACCENT_ROM = "#4F46E5"  # Indigo 600
    ACCENT_RAM = "#10B981"  # Emerald 500

    PRIMARY_BTN = "#2563EB"
    PRIMARY_BTN_HOVER = "#1D4ED8"

    # Stylesheet
    STYLESHEET = f"""
        QMainWindow {{
            background-color: {BG_MAIN};
        }}
        QWidget {{
            font-family: 'Segoe UI', 'Microsoft YaHei', sans-serif;
            font-size: 13px;
            color: {TEXT_PRIMARY};
        }}

        /* Card Style */
        QFrame#Card {{
            background-color: {BG_CARD};
            border-radius: 8px;
            border: 1px solid {BORDER};
        }}

        /* Typography */
        QLabel#Title {{
            font-size: 18px;
            font-weight: 600;
            color: {TEXT_PRIMARY};
        }}
        QLabel#Subtitle {{
            font-size: 12px;
            font-weight: 500;
            color: {TEXT_SECONDARY};
            text-transform: uppercase;
            letter-spacing: 0.5px;
        }}
        QLabel#StatValue {{
            font-size: 24px;
            font-weight: 700;
            color: {TEXT_PRIMARY};
        }}

        /* Inputs & Buttons */
        QLineEdit, QComboBox {{
            padding: 8px 12px;
            border: 1px solid {BORDER};
            border-radius: 6px;
            background-color: {BG_CARD};
            selection-background-color: {PRIMARY_BTN};
        }}
        QLineEdit:focus, QComboBox:focus {{
            border: 1px solid {PRIMARY_BTN};
        }}
        QComboBox::drop-down {{
            border: none;
            width: 24px;
        }}

        QPushButton {{
            padding: 8px 16px;
            background-color: {PRIMARY_BTN};
            color: white;
            border: none;
            border-radius: 6px;
            font-weight: 600;
        }}
        QPushButton:hover {{
            background-color: {PRIMARY_BTN_HOVER};
        }}
        QPushButton:disabled {{
            background-color: #9CA3AF;
            color: #F3F4F6;
        }}

        /* Tree Widget */
        QTreeWidget {{
            background-color: {BG_CARD};
            border: 1px solid {BORDER};
            border-radius: 8px;
            outline: none;
        }}
        QTreeWidget::item {{
            padding: 4px;
            border-bottom: 1px solid {BG_MAIN};
        }}
        QTreeWidget::item:hover {{
            background-color: #F9FAFB;
        }}
        QTreeWidget::item:selected {{
            background-color: #EFF6FF;
            color: {PRIMARY_BTN};
        }}
        QHeaderView::section {{
            background-color: #F9FAFB;
            padding: 8px;
            border: none;
            border-bottom: 2px solid {BORDER};
            font-weight: 600;
            color: {TEXT_SECONDARY};
            text-transform: uppercase;
            font-size: 11px;
        }}

        /* Tabs */
        QTabWidget::pane {{
            border: none;
        }}
        QTabBar::tab {{
            background: transparent;
            color: {TEXT_SECONDARY};
            padding: 10px 20px;
            font-weight: 600;
            border-bottom: 2px solid transparent;
        }}
        QTabBar::tab:selected {{
            color: {PRIMARY_BTN};
            border-bottom: 2px solid {PRIMARY_BTN};
        }}
        QTabBar::tab:hover {{
            color: {TEXT_PRIMARY};
        }}

        /* Progress Bar */
        QProgressBar {{
            border: none;
            background-color: #E5E7EB;
            border-radius: 4px;
            height: 8px;
            text-align: right;
        }}
        QProgressBar::chunk {{
            border-radius: 4px;
        }}
    """
