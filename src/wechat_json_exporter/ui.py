from __future__ import annotations

import sys
from datetime import datetime, time
from pathlib import Path

from PySide6.QtCore import QDate, Qt, QThread, Signal
from PySide6.QtWidgets import (
    QApplication,
    QCheckBox,
    QComboBox,
    QDateEdit,
    QFileDialog,
    QFrame,
    QGridLayout,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QMainWindow,
    QMessageBox,
    QProgressBar,
    QPushButton,
    QVBoxLayout,
    QWidget,
)

from .exporter import export_json
from .sources import WeChat4Account, WeChat4LocalSource, discover_wechat4_accounts


class LoadWorker(QThread):
    progress = Signal(str)
    completed = Signal(object)
    failed = Signal(str)

    def __init__(self, account: str) -> None:
        super().__init__()
        self.account = account

    def run(self) -> None:
        try:
            source = WeChat4LocalSource(
                self.account or None,
                progress=lambda _current, _total, label: self.progress.emit(label),
            )
        except Exception as exc:
            self.failed.emit(f"{type(exc).__name__}: {exc}")
        else:
            self.completed.emit(source)


class ExportWorker(QThread):
    completed = Signal(object)
    failed = Signal(str)

    def __init__(
        self,
        source: WeChat4LocalSource,
        conversation_id: str,
        output: Path,
        start: datetime | None,
        end: datetime | None,
    ) -> None:
        super().__init__()
        self.source = source
        self.conversation_id = conversation_id
        self.output = output
        self.start_at = start
        self.end_at = end

    def run(self) -> None:
        try:
            result = export_json(
                self.source,
                self.conversation_id,
                self.output,
                self.start_at,
                self.end_at,
            )
        except Exception as exc:
            self.failed.emit(f"{type(exc).__name__}: {exc}")
        else:
            self.completed.emit(result)


class MainWindow(QMainWindow):
    def __init__(self) -> None:
        super().__init__()
        self.setWindowTitle("WeChat JSON Exporter（微信聊天记录导出器）")
        self.resize(760, 560)
        self.source: WeChat4LocalSource | None = None
        self.load_worker: LoadWorker | None = None
        self.export_worker: ExportWorker | None = None

        root = QWidget()
        root.setObjectName("app")
        layout = QVBoxLayout(root)
        layout.setContentsMargins(18, 18, 18, 18)
        layout.setSpacing(12)

        header = QFrame()
        header.setObjectName("header")
        header_layout = QVBoxLayout(header)
        header_layout.setContentsMargins(18, 14, 18, 14)
        header_layout.setSpacing(2)
        title = QLabel("微信聊天记录导出")
        title.setObjectName("title")
        subtitle = QLabel("从本地微信数据库安全导出 JSON 聊天记录")
        subtitle.setObjectName("subtitle")
        header_layout.addWidget(title)
        header_layout.addWidget(subtitle)
        layout.addWidget(header)

        card = QFrame()
        card.setObjectName("card")
        card_layout = QGridLayout(card)
        card_layout.setContentsMargins(16, 16, 16, 16)
        card_layout.setHorizontalSpacing(12)
        card_layout.setVerticalSpacing(14)
        card_layout.setColumnMinimumWidth(0, 86)
        card_layout.setColumnStretch(1, 1)

        self.account_combo = QComboBox()
        self._refresh_accounts()
        connect = QPushButton("连接")
        connect.setObjectName("connectButton")
        connect.setFixedSize(72, 32)
        connect.clicked.connect(self._load_source)
        self.account_combo.setStyleSheet("color: #20242a;")
        card_layout.addWidget(self._field_label("连接"), 0, 0)
        card_layout.addWidget(connect, 0, 1)
        card_layout.addWidget(self._field_label(""), 0, 2)

        card_layout.addWidget(self._field_label("微信用户"), 1, 0)
        card_layout.addWidget(self.account_combo, 1, 1, 1, 3)

        self.conversation_combo = QComboBox()
        self.conversation_combo.setEditable(False)
        self.conversation_combo.setMaxVisibleItems(12)
        self.conversation_combo.setStyleSheet("color: #20242a;")
        card_layout.addWidget(self._field_label("聊天对象"), 2, 0)
        card_layout.addWidget(self.conversation_combo, 2, 1, 1, 3)

        date_card = QFrame()
        date_card.setObjectName("dateCard")
        date_layout = QVBoxLayout(date_card)
        date_layout.setContentsMargins(10, 8, 10, 8)
        date_layout.setSpacing(6)

        quick_row = QHBoxLayout()
        quick_row.setContentsMargins(0, 0, 0, 0)
        quick_row.setSpacing(6)
        for label, days in (("7天", 7), ("30天", 30), ("半年", 183), ("1年", 365)):
            button = QPushButton(label)
            button.setObjectName("quickButton")
            button.clicked.connect(lambda _checked=False, d=days: self._set_quick_range(d))
            quick_row.addWidget(button)
        all_button = QPushButton("全部")
        all_button.setObjectName("quickButton")
        all_button.clicked.connect(self._clear_date_range)
        quick_row.addWidget(all_button)
        quick_row.addStretch()
        date_layout.addLayout(quick_row)

        date_fields = QHBoxLayout()
        date_fields.setContentsMargins(0, 0, 0, 0)
        date_fields.setSpacing(8)

        self.start_check = QCheckBox("使用开始日期")
        self.start_date = QDateEdit(calendarPopup=True)
        self.start_date.setDate(QDate.currentDate())
        self.start_date.setDisplayFormat("yyyy-MM-dd")
        self.start_date.setFixedWidth(150)
        self.start_date.setStyleSheet("color: #20242a;")
        self.start_check.setChecked(True)
        date_fields.addWidget(self.start_check)
        date_fields.addWidget(self.start_date)
        self.start_date.setDate(QDate.currentDate().addYears(-1))

        self.end_check = QCheckBox("使用结束日期")
        self.end_date = QDateEdit(calendarPopup=True)
        self.end_date.setDate(QDate.currentDate())
        self.end_date.setDisplayFormat("yyyy-MM-dd")
        self.end_date.setFixedWidth(150)
        self.end_date.setStyleSheet("color: #20242a;")
        self.end_check.setChecked(True)
        date_fields.addWidget(self.end_check)
        date_fields.addWidget(self.end_date)
        date_fields.addStretch()
        date_layout.addLayout(date_fields)
        self.start_date.dateChanged.connect(self._sync_date_limits)
        self.end_date.dateChanged.connect(self._sync_date_limits)
        card_layout.addWidget(self._field_label("日期范围"), 3, 0)
        card_layout.addWidget(date_card, 3, 1, 1, 3)

        self.output_edit = QLineEdit()
        self.output_edit.setText(str(Path.cwd() / "data" / "chat.json"))
        self.output_edit.setObjectName("outputEdit")
        self.output_edit.setFixedHeight(32)
        browse_output = QPushButton("选择位置")
        browse_output.setObjectName("secondaryButton")
        browse_output.setFixedSize(72, 28)
        browse_output.clicked.connect(self._browse_output)
        card_layout.addWidget(self._field_label("JSON 输出"), 4, 0)
        card_layout.addWidget(self.output_edit, 4, 1, 1, 2)
        card_layout.addWidget(browse_output, 4, 3)

        layout.addWidget(card)
        self.status = QLabel("请选择微信用户并连接")
        self.status.setObjectName("status")
        self.progress = QProgressBar()
        self.progress.setVisible(False)
        layout.addWidget(self.status)
        layout.addWidget(self.progress)
        self.export_button = QPushButton("导出 JSON")
        self.export_button.setObjectName("primaryButton")
        self.export_button.clicked.connect(self._export)
        self.export_button.setEnabled(False)
        layout.addWidget(self.export_button)
        self.setCentralWidget(root)
        self._apply_theme()

        self._conversations: list[tuple[str, str]] = []
        self._filtering_conversations = False

    def _field_label(self, text: str) -> QLabel:
        label = QLabel(text)
        label.setObjectName("fieldLabel")
        label.setAlignment(Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter)
        return label

    def _set_quick_range(self, days: int) -> None:
        self.start_check.setChecked(True)
        self.end_check.setChecked(True)
        self.end_date.setDate(QDate.currentDate())
        if days == 365:
            self.start_date.setDate(QDate.currentDate().addYears(-1))
        else:
            self.start_date.setDate(QDate.currentDate().addDays(-(days - 1)))

    def _clear_date_range(self) -> None:
        self.start_check.setChecked(False)
        self.end_check.setChecked(False)

    def _sync_date_limits(self, *_args) -> None:
        if self.start_check.isChecked():
            self.end_date.setMinimumDate(self.start_date.date())
        else:
            self.end_date.setMinimumDate(QDate(1900, 1, 1))
        if self.end_check.isChecked():
            self.start_date.setMaximumDate(self.end_date.date())
        else:
            self.start_date.setMaximumDate(QDate(2100, 12, 31))

    def _apply_theme(self) -> None:
        self.setStyleSheet(
            """
            QWidget#app {
                background: #f5f6f8;
                color: #20242a;
                font-family: "Microsoft YaHei UI", "Segoe UI", sans-serif;
                font-size: 13px;
            }
            QFrame#header {
                background: #ffffff;
                border: 1px solid #dde1e7;
                border-radius: 8px;
            }
            QLabel#title {
                color: #20242a;
                font-size: 18px;
                font-weight: 600;
            }
            QLabel#subtitle {
                color: #69707a;
                font-size: 12px;
            }
            QLabel#fieldLabel {
                color: #505862;
                font-size: 13px;
                font-weight: 600;
            }
            QFrame#card {
                background: white;
                border: 1px solid #dde1e7;
                border-radius: 8px;
            }
            QFrame#dateCard {
                background: #f9fafb;
                border: 1px solid #e5e7eb;
                border-radius: 6px;
            }
            QComboBox, QLineEdit, QDateEdit {
                background: white;
                color: #20242a;
                border: 1px solid #d1d5db;
                border-radius: 6px;
                min-height: 32px;
                padding: 3px 8px;
                selection-background-color: #dbeafe;
                selection-color: #20242a;
            }
            QLineEdit#outputEdit {
                min-height: 32px;
                max-height: 32px;
                padding-top: 0px;
                padding-bottom: 0px;
            }
            QLineEdit:disabled, QComboBox:disabled, QDateEdit:disabled {
                color: #20242a;
            }
            QLineEdit[echoMode="0"] {
                color: #20242a;
            }
            QComboBox:focus, QLineEdit:focus, QDateEdit:focus {
                border: 1px solid #3977c9;
            }
            QComboBox::drop-down, QDateEdit::drop-down {
                border: none;
                width: 28px;
            }
            QComboBox QAbstractItemView {
                background: white;
                color: #20242a;
                border: 1px solid #d1d5db;
                selection-background-color: #e8eef8;
                selection-color: #20242a;
                outline: none;
            }
            QCalendarWidget {
                background: white;
                color: #20242a;
            }
            QCheckBox {
                spacing: 7px;
                color: #505862;
            }
            QPushButton {
                border-radius: 6px;
                min-height: 20px;
                padding: 6px 12px;
            }
            QPushButton#secondaryButton {
                background: #ffffff;
                color: #374151;
                border: 1px solid #d1d5db;
            }
            QPushButton#secondaryButton:hover {
                background: #f3f4f6;
            }
            QPushButton#connectButton {
                background: #18875f;
                color: white;
                border: none;
                border-radius: 6px;
                font-size: 12px;
                font-weight: 600;
                min-height: 28px;
                max-height: 32px;
                padding: 4px 12px;
            }
            QPushButton#connectButton:hover {
                background: #13724f;
            }
            QPushButton#connectButton:pressed {
                background: #105f42;
            }
            QPushButton#quickButton {
                background: #f3f4f6;
                color: #374151;
                border: 1px solid #d1d5db;
                min-height: 26px;
                padding: 3px 9px;
            }
            QPushButton#quickButton:hover {
                background: #e5e7eb;
            }
            QPushButton#primaryButton {
                background: #2563eb;
                color: white;
                font-weight: 600;
                min-height: 40px;
                border: none;
            }
            QPushButton#primaryButton:hover {
                background: #1d4ed8;
            }
            QPushButton#primaryButton:disabled {
                background: #cbd5e1;
                color: #64748b;
            }
            QLabel#status {
                color: #69707a;
                padding: 2px 2px;
            }
            QProgressBar {
                border: none;
                border-radius: 5px;
                background: #e5eaf1;
                height: 8px;
                text-align: center;
            }
            QProgressBar::chunk {
                border-radius: 5px;
                background: #2563eb;
            }
            QCalendarWidget {
                background: white;
            }
            """
        )

    def _refresh_accounts(self) -> None:
        self.account_combo.clear()
        accounts = discover_wechat4_accounts()
        for account in accounts:
            self.account_combo.addItem(account.id, str(account.account_dir))
        if not accounts:
            self.account_combo.addItem("自动检测（未发现账户）", "")

    def _browse_account(self) -> None:
        path = QFileDialog.getExistingDirectory(self, "选择微信 4.x 用户目录")
        if path:
            self.account_combo.insertItem(0, Path(path).name, path)
            self.account_combo.setCurrentIndex(0)

    def _load_source(self) -> None:
        account = str(self.account_combo.currentData() or "")
        self.status.setText("正在读取微信数据库密钥...")
        self.progress.setVisible(True)
        self.progress.setRange(0, 0)
        self.export_button.setEnabled(False)
        self.load_worker = LoadWorker(account)
        self.load_worker.progress.connect(lambda text: self.status.setText(text))
        self.load_worker.completed.connect(self._source_loaded)
        self.load_worker.failed.connect(self._load_failed)
        self.load_worker.start()

    def _source_loaded(self, source: WeChat4LocalSource) -> None:
        self.source = source
        self.progress.setVisible(False)
        conversations = source.list_conversations()
        self._conversations = [(item.name, item.id) for item in conversations]
        self._filter_conversations()
        self.export_button.setEnabled(self.conversation_combo.count() > 0)
        self.status.setText(f"已加载 {len(conversations)} 个聊天会话")

    def _load_failed(self, error: str) -> None:
        self.progress.setVisible(False)
        self.status.setText("连接失败")
        QMessageBox.critical(self, "连接失败", error)

    def _filter_conversations(self, query: str | None = None) -> None:
        self.conversation_combo.clear()
        for name, conversation_id in self._conversations:
            self.conversation_combo.addItem(name, conversation_id)
        if self.conversation_combo.count() == 0:
            self.conversation_combo.addItem("未找到聊天对象", "")
        if self.conversation_combo.count() > 0:
            self.conversation_combo.setCurrentIndex(0)
        has_conversation = bool(self.conversation_combo.currentData())
        self.export_button.setEnabled(self.source is not None and has_conversation)

    def _browse_output(self) -> None:
        default_dir = Path.cwd() / "data"
        default_dir.mkdir(parents=True, exist_ok=True)
        path, _ = QFileDialog.getSaveFileName(
            self,
            "导出 JSON",
            str(default_dir / "chat.json"),
            "JSON files (*.json)",
        )
        if path:
            self.output_edit.setText(path if path.lower().endswith(".json") else path + ".json")

    def _export(self) -> None:
        if self.source is None or self.conversation_combo.currentIndex() < 0:
            return
        output_text = self.output_edit.text().strip()
        if not output_text:
            self._browse_output()
            output_text = self.output_edit.text().strip()
            if not output_text:
                return
        start = (
            datetime.combine(self.start_date.date().toPython(), time.min)
            if self.start_check.isChecked()
            else None
        )
        end = (
            datetime.combine(self.end_date.date().toPython(), time.max)
            if self.end_check.isChecked()
            else None
        )
        if start is not None and end is not None and start > end:
            QMessageBox.warning(self, "时间范围无效", "开始时间不能晚于结束时间")
            return
        self.status.setText("正在导出...")
        self.export_button.setEnabled(False)
        self.export_worker = ExportWorker(
            self.source,
            str(self.conversation_combo.currentData()),
            Path(output_text),
            start,
            end,
        )
        self.export_worker.completed.connect(self._export_completed)
        self.export_worker.failed.connect(self._export_failed)
        self.export_worker.start()

    def _export_completed(self, result: tuple[Path, int]) -> None:
        output, count = result
        self.status.setText(f"已导出 {count} 条消息")
        self.export_button.setEnabled(True)
        QMessageBox.information(self, "导出完成", f"已生成：\n{output}")

    def _export_failed(self, error: str) -> None:
        self.status.setText("导出失败")
        self.export_button.setEnabled(True)
        QMessageBox.critical(self, "导出失败", error)

    def closeEvent(self, event) -> None:
        if self.source is not None:
            self.source.close()
        super().closeEvent(event)


def main() -> int:
    app = QApplication(sys.argv)
    app.setApplicationName("WeChat JSON Exporter")
    window = MainWindow()
    window.show()
    return app.exec()
