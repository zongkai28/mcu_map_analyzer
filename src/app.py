import os
import sys

from PySide6.QtCore import Qt, QTimer
from PySide6.QtGui import QColor, QDragEnterEvent, QDropEvent
from PySide6.QtWidgets import (
    QApplication,
    QComboBox,
    QFileDialog,
    QFrame,
    QGraphicsDropShadowEffect,
    QHBoxLayout,
    QHeaderView,
    QLabel,
    QLineEdit,
    QMainWindow,
    QMessageBox,
    QProgressBar,
    QPushButton,
    QTabWidget,
    QTreeWidget,
    QTreeWidgetItem,
    QVBoxLayout,
    QWidget,
)
from watchdog.events import FileSystemEventHandler
from watchdog.observers import Observer

from src.parser import MapParser
from src.theme import ModernTheme


class FileChangeHandler(FileSystemEventHandler):
    def __init__(self, callback):
        self.callback = callback
        self.last_modified = 0

    def on_modified(self, event):
        if not event.is_directory:
            import time

            current_time = time.time()
            if current_time - self.last_modified > 0.5:
                self.last_modified = current_time
                self.callback(event.src_path)


class NumericTreeWidgetItem(QTreeWidgetItem):
    def __lt__(self, other):
        try:
            tree = self.treeWidget()
            if not tree:
                return False

            column = tree.sortColumn()
            val1 = self.data(column, Qt.UserRole)
            val2 = other.data(column, Qt.UserRole)

            if val1 is None:
                val1 = 0
            if val2 is None:
                val2 = 0

            return val1 < val2
        except Exception:
            return False


class ModernWindow(QMainWindow):
    def __init__(self):
        super().__init__()
        self.setWindowTitle("Map Analyzer")
        self.resize(1200, 800)
        self.setAcceptDrops(True)

        self.setStyleSheet(ModernTheme.STYLESHEET)

        self.parser = MapParser()
        self.current_file = None
        self.observer = None

        self.region_trees = []
        self.analysis_plans = {
            "Summary report": {
                "suffix": "summary",
                "generator": "summary",
                "description": "ROM/RAM usage and top module consumers",
            },
            "Detailed report": {
                "suffix": "detail",
                "generator": "detail",
                "description": "All regions with module-level breakdown",
            },
        }

        self.init_ui()

    def init_ui(self):
        central = QWidget()
        self.setCentralWidget(central)

        layout = QVBoxLayout(central)
        layout.setContentsMargins(20, 20, 20, 20)
        layout.setSpacing(20)

        # --- Top Header ---
        header_layout = QHBoxLayout()

        title_box = QVBoxLayout()
        self.file_label = QLabel("No File Loaded")
        self.file_label.setObjectName("Title")
        self.device_label = QLabel("Drag & drop a .map file to start")
        self.device_label.setObjectName("Subtitle")
        title_box.addWidget(self.file_label)
        title_box.addWidget(self.device_label)

        header_layout.addLayout(title_box)
        header_layout.addStretch()

        self.search_bar = QLineEdit()
        self.search_bar.setPlaceholderText("Search symbols...")
        self.search_bar.setFixedWidth(300)
        self.search_bar.textChanged.connect(self.filter_data)

        self.open_btn = QPushButton("Open File")
        self.open_btn.setCursor(Qt.PointingHandCursor)
        self.open_btn.clicked.connect(self.open_file_dialog)

        header_layout.addWidget(self.search_bar)
        header_layout.addWidget(self.open_btn)

        layout.addLayout(header_layout)

        # --- Analysis controls ---
        action_frame = QFrame()
        action_frame.setObjectName("Card")
        action_layout = QHBoxLayout(action_frame)
        action_layout.setContentsMargins(16, 14, 16, 14)
        action_layout.setSpacing(12)

        plan_label = QLabel("Analysis Plan")
        plan_label.setObjectName("Subtitle")

        self.plan_combo = QComboBox()
        self.plan_combo.addItems(self.analysis_plans.keys())
        self.plan_combo.setMinimumWidth(180)
        self.plan_combo.currentTextChanged.connect(self.update_plan_description)

        self.plan_description = QLabel()
        self.plan_description.setObjectName("Subtitle")
        self.plan_description.setTextInteractionFlags(Qt.TextSelectableByMouse)

        self.run_btn = QPushButton("Run Analysis")
        self.run_btn.setCursor(Qt.PointingHandCursor)
        self.run_btn.setEnabled(False)
        self.run_btn.clicked.connect(self.run_selected_analysis)

        self.output_label = QLabel("Select a map file, choose a plan, then run.")
        self.output_label.setObjectName("Subtitle")
        self.output_label.setTextInteractionFlags(Qt.TextSelectableByMouse)

        action_layout.addWidget(plan_label)
        action_layout.addWidget(self.plan_combo)
        action_layout.addWidget(self.plan_description, 1)
        action_layout.addWidget(self.run_btn)

        layout.addWidget(action_frame)
        layout.addWidget(self.output_label)
        self.update_plan_description(self.plan_combo.currentText())

        # --- Dashboard Cards (Global Overview) ---
        dash_layout = QHBoxLayout()
        dash_layout.setSpacing(20)

        self.rom_card = self.create_stat_card(
            "GLOBAL ROM USAGE", ModernTheme.ACCENT_ROM
        )
        dash_layout.addWidget(self.rom_card["frame"])

        self.ram_card = self.create_stat_card(
            "GLOBAL RAM USAGE", ModernTheme.ACCENT_RAM
        )
        dash_layout.addWidget(self.ram_card["frame"])

        layout.addLayout(dash_layout)

        # --- Content Area (Tabs) ---
        self.tabs = QTabWidget()
        layout.addWidget(self.tabs)

    def create_stat_card(self, title, color):
        frame = QFrame()
        frame.setObjectName("Card")
        frame.setFixedHeight(120)

        shadow = QGraphicsDropShadowEffect()
        shadow.setBlurRadius(15)
        shadow.setColor(QColor(0, 0, 0, 15))
        shadow.setOffset(0, 4)
        frame.setGraphicsEffect(shadow)

        layout = QVBoxLayout(frame)
        layout.setContentsMargins(20, 20, 20, 20)

        header = QHBoxLayout()
        title_lbl = QLabel(title)
        title_lbl.setObjectName("Subtitle")
        title_lbl.setStyleSheet(f"color: {color};")
        header.addWidget(title_lbl)
        header.addStretch()

        value_lbl = QLabel("0 B / 0 B")
        value_lbl.setObjectName("StatValue")

        bar = QProgressBar()
        bar.setStyleSheet(
            f"QProgressBar::chunk {{ background-color: {color}; border-radius: 4px; }}"
        )
        bar.setValue(0)

        layout.addLayout(header)
        layout.addWidget(value_lbl)
        layout.addStretch()
        layout.addWidget(bar)

        return {"frame": frame, "value": value_lbl, "bar": bar}

    def create_tree(self):
        tree = QTreeWidget()
        tree.setColumnCount(4)
        tree.setHeaderLabels(["Object / Symbol", "Address", "Size", "Ratio"])

        header = tree.header()
        header.setSectionResizeMode(0, QHeaderView.Stretch)
        header.setSectionResizeMode(1, QHeaderView.ResizeToContents)
        header.setSectionResizeMode(2, QHeaderView.ResizeToContents)
        header.setSectionResizeMode(3, QHeaderView.ResizeToContents)

        tree.setSortingEnabled(False)
        return tree

    def update_stat_card(self, card, data):
        used = data["used"]
        total = data["total"]

        percent = 0
        if total > 0:
            percent = int((used / total) * 100)

        card["bar"].setValue(percent)
        card["value"].setText(f"{self.format_bytes(used)} / {self.format_bytes(total)}")
        card["frame"].setToolTip(f"{percent}% Used")

    def dragEnterEvent(self, event: QDragEnterEvent):
        if event.mimeData().hasUrls():
            event.accept()
        else:
            event.ignore()

    def dropEvent(self, event: QDropEvent):
        files = [u.toLocalFile() for u in event.mimeData().urls()]
        if files:
            self.load_file(files[0])

    def open_file_dialog(self):
        file_path, _ = QFileDialog.getOpenFileName(
            self, "Open Map File", "", "Map Files (*.map);;All Files (*)"
        )
        if file_path:
            self.load_file(file_path)

    def load_file(self, file_path):
        print(f"Loading file: {file_path}")
        self.run_btn.setEnabled(False)
        self.output_label.setText("Loading map file...")

        if self.observer:
            self.observer.stop()
            self.observer.join()
            self.observer = None

        if self.parser.parse(file_path):
            self.current_file = file_path
            self.file_label.setText(os.path.basename(file_path))
            self.device_label.setText(
                f"Device: {self.parser.device_name} | {file_path}"
            )
            self.update_display()
            self.setup_watcher(file_path)
            self.run_btn.setEnabled(True)
            self.output_label.setText(
                "Map loaded. Analysis output will be saved beside the map file."
            )
        else:
            self.current_file = None
            self.file_label.setText("No File Loaded")
            self.device_label.setText("Could not parse the selected map file")
            self.output_label.setText("Load failed. Choose another map file.")
            QMessageBox.warning(
                self,
                "Map Analyzer",
                f"Could not parse map file:\n{file_path}",
            )

    def update_plan_description(self, plan_name):
        plan = self.analysis_plans.get(plan_name)
        if plan:
            self.plan_description.setText(plan["description"])

    def run_selected_analysis(self):
        if not self.current_file:
            QMessageBox.warning(self, "Map Analyzer", "Select a map file first.")
            return

        plan_name = self.plan_combo.currentText()
        plan = self.analysis_plans[plan_name]
        output_path = self.build_output_path(self.current_file, plan["suffix"])

        self.run_btn.setEnabled(False)
        self.output_label.setText(f"Running {plan_name}...")
        QApplication.processEvents()

        try:
            from src.reporter import generate_report, generate_report_detail

            if plan["generator"] == "detail":
                generate_report_detail(self.parser, output_path)
            else:
                generate_report(self.parser, output_path)

            self.output_label.setText(f"Saved: {output_path}")
            QMessageBox.information(
                self,
                "Analysis Complete",
                f"Analysis result saved to:\n{output_path}",
            )
        except Exception as e:
            self.output_label.setText(f"Analysis failed: {e}")
            QMessageBox.critical(
                self,
                "Analysis Failed",
                f"Failed to generate analysis result:\n{e}",
            )
        finally:
            self.run_btn.setEnabled(True)

    def build_output_path(self, map_path, suffix):
        directory = os.path.dirname(map_path)
        base_name = os.path.splitext(os.path.basename(map_path))[0]
        return os.path.join(directory, f"{base_name}_{suffix}_report.png")

    def setup_watcher(self, file_path):
        self.observer = Observer()
        handler = FileChangeHandler(self.reload_file)
        self.observer.schedule(handler, os.path.dirname(file_path), recursive=False)
        self.observer.start()

    def reload_file(self, file_path):
        if self.current_file and os.path.abspath(file_path) == os.path.abspath(
            self.current_file
        ):
            print("File changed, reloading...")
            QTimer.singleShot(0, lambda: self.load_file(self.current_file))

    def update_display(self):
        try:
            # 1. Update Global Overview Cards
            usage = self.parser.get_memory_usage()
            self.update_stat_card(self.rom_card, usage["ROM"])
            self.update_stat_card(self.ram_card, usage["RAM"])

            # 2. Update Tabs
            self.tabs.clear()
            self.region_trees = []

            # Get detail regions
            regions = self.parser.get_regions_details()
            # Sort: ROMs first, then RAMs, then Unknown
            regions.sort(
                key=lambda r: (
                    0 if r["type"] == "ROM" else 1 if r["type"] == "RAM" else 2,
                    r["name"],
                )
            )

            for region in regions:
                region_name = region["name"]
                modules = self.parser.get_modules(region_filter=region_name)

                # Container
                tab_widget = QWidget()
                vbox = QVBoxLayout(tab_widget)
                vbox.setContentsMargins(10, 10, 10, 10)
                vbox.setSpacing(10)

                # Info Bar
                info_layout = QHBoxLayout()
                info_label = QLabel(f"<b>{region_name}</b> ({region['type']})")
                info_label.setStyleSheet("font-size: 14px;")

                usage_str = f"{self.format_bytes(region['used'])} / {self.format_bytes(region['length'])}"
                if region["length"] == 0:
                    usage_str = f"{self.format_bytes(region['used'])} (Max Unknown)"

                stat_label = QLabel(usage_str)
                stat_label.setAlignment(Qt.AlignRight | Qt.AlignVCenter)

                info_layout.addWidget(info_label)
                info_layout.addStretch()
                info_layout.addWidget(stat_label)

                vbox.addLayout(info_layout)

                # Progress Bar
                pbar = QProgressBar()
                pbar.setFixedHeight(8)
                pbar.setTextVisible(False)
                color = (
                    ModernTheme.ACCENT_ROM
                    if region["type"] == "ROM"
                    else ModernTheme.ACCENT_RAM
                )
                if region["type"] == "Unknown":
                    color = "#95a5a6"  # Gray

                pbar.setStyleSheet(
                    f"QProgressBar {{ background: #e0e0e0; border-radius: 4px; border: none; }} QProgressBar::chunk {{ background-color: {color}; border-radius: 4px; }}"
                )

                percent = 0
                if region["length"] > 0:
                    percent = int((region["used"] / region["length"]) * 100)
                    if percent > 100:
                        percent = 100
                elif region["used"] > 0:
                    # If length is 0 but used > 0 (e.g. Unknown region), show full bar or indeterminate?
                    # Let's show full bar to indicate presence
                    percent = 100

                pbar.setValue(percent)
                vbox.addWidget(pbar)

                # Tree
                tree = self.create_tree()
                self.populate_tree(tree, modules, region["length"])
                vbox.addWidget(tree)

                self.tabs.addTab(tab_widget, region_name)
                self.region_trees.append(tree)

        except Exception as e:
            print(f"ERROR: Failed to update display - {e}")
            import traceback

            traceback.print_exc()

    def format_bytes(self, size):
        for unit in ["B", "KB", "MB"]:
            if size < 1024:
                return f"{size:.1f} {unit}"
            size /= 1024
        return f"{size:.1f} GB"

    def populate_tree(self, tree, modules, total_size):
        tree.clear()
        tree.setSortingEnabled(False)

        top_items = []

        for mod in modules:
            mod_item = NumericTreeWidgetItem()
            mod_item.setText(0, mod["name"])

            mod_item.setText(1, f"0x{mod['address']:08X}")
            mod_item.setData(1, Qt.UserRole, mod["address"])

            mod_item.setText(2, self.format_bytes(mod["size"]))
            mod_item.setData(2, Qt.UserRole, mod["size"])

            if total_size > 0:
                ratio = (mod["size"] / total_size) * 100
                mod_item.setText(3, f"{ratio:.2f}%")
                mod_item.setData(3, Qt.UserRole, ratio)
            else:
                mod_item.setText(3, "-")
                mod_item.setData(3, Qt.UserRole, 0)

            # Make module text slightly bolder
            font = mod_item.font(0)
            font.setBold(True)
            mod_item.setFont(0, font)

            for sym in mod["symbols"]:
                sym_item = NumericTreeWidgetItem(mod_item)
                sym_item.setText(0, sym["name"])

                sym_item.setText(1, f"0x{sym['address']:08X}")
                sym_item.setData(1, Qt.UserRole, sym["address"])

                sym_item.setText(2, self.format_bytes(sym["size"]))
                sym_item.setData(2, Qt.UserRole, sym["size"])

                if total_size > 0:
                    sym_ratio = (sym["size"] / total_size) * 100
                    sym_item.setText(3, f"{sym_ratio:.2f}%")
                    sym_item.setData(3, Qt.UserRole, sym_ratio)
                else:
                    sym_item.setText(3, "-")
                    sym_item.setData(3, Qt.UserRole, 0)

            top_items.append(mod_item)

        tree.addTopLevelItems(top_items)
        tree.setSortingEnabled(True)

    def filter_data(self):
        search_text = self.search_bar.text().lower()

        for tree in self.region_trees:
            self.filter_tree(tree, search_text)

    def filter_tree(self, tree, search_text):
        root = tree.invisibleRootItem()
        for i in range(root.childCount()):
            mod_item = root.child(i)
            # Check module name
            mod_match = search_text in mod_item.text(0).lower()

            # Check children
            child_match = False
            for j in range(mod_item.childCount()):
                sym_item = mod_item.child(j)
                if search_text in sym_item.text(0).lower():
                    sym_item.setHidden(False)
                    child_match = True
                else:
                    sym_item.setHidden(True)

            mod_item.setHidden(not (mod_match or child_match))
            if search_text and (mod_match or child_match):
                mod_item.setExpanded(True)
            elif not search_text:
                mod_item.setExpanded(False)

    def closeEvent(self, event):
        if self.observer:
            self.observer.stop()
            self.observer.join()
        event.accept()


if __name__ == "__main__":
    app = QApplication(sys.argv)
    window = ModernWindow()
    window.show()
    sys.exit(app.exec())
