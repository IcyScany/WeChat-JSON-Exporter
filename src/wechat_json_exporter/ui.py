from __future__ import annotations

import sys
from datetime import datetime, time
from pathlib import Path

from PySide6.QtCore import QDate, QThread, Signal
from PySide6.QtWidgets import (
    QApplication,
    QCheckBox,
    QComboBox,
    QDateEdit,
    QFileDialog,
    QFormLayout,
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
        self.resize(720, 520)
        self.source: WeChat4LocalSource | None = None
        self.load_worker: LoadWorker | None = None
        self.export_worker: ExportWorker | None = None

        root = QWidget()
        layout = QVBoxLayout(root)
        form = QFormLayout()

        self.account_combo = QComboBox()
        self._refresh_accounts()
        account_browse = QPushButton("选择目录")
        account_browse.clicked.connect(self._browse_account)
        account_row = QHBoxLayout()
        account_row.addWidget(self.account_combo, 1)
        account_row.addWidget(account_browse)
        account_widget = QWidget()
        account_widget.setLayout(account_row)
        form.addRow("微信用户", account_widget)

        connect = QPushButton("连接微信")
        connect.clicked.connect(self._load_source)
        form.addRow("", connect)

        self.conversation_combo = QComboBox()
        search_row = QHBoxLayout()
        self.conversation_search = QLineEdit()
        self.conversation_search.setPlaceholderText("搜索联系人或群聊")
        self.conversation_search.textChanged.connect(self._filter_conversations)
        search_row.addWidget(self.conversation_search)
        search_row.addWidget(self.conversation_combo, 1)
        search_widget = QWidget()
        search_widget.setLayout(search_row)
        form.addRow("聊天对象", search_widget)

        self.start_check = QCheckBox("启用开始时间")
        self.start_date = QDateEdit(calendarPopup=True)
        self.start_date.setDate(QDate.currentDate())
        self.start_check.toggled.connect(self.start_date.setEnabled)
        self.start_date.setEnabled(False)
        form.addRow(self.start_check)
        form.addRow("开始日期", self.start_date)

        self.end_check = QCheckBox("启用结束时间")
        self.end_date = QDateEdit(calendarPopup=True)
        self.end_date.setDate(QDate.currentDate())
        self.end_check.toggled.connect(self.end_date.setEnabled)
        self.end_date.setEnabled(False)
        form.addRow(self.end_check)
        form.addRow("结束日期", self.end_date)

        output_row = QHBoxLayout()
        self.output_edit = QLineEdit()
        browse_output = QPushButton("选择位置")
        browse_output.clicked.connect(self._browse_output)
        output_row.addWidget(self.output_edit, 1)
        output_row.addWidget(browse_output)
        output_widget = QWidget()
        output_widget.setLayout(output_row)
        form.addRow("JSON 输出", output_widget)

        layout.addLayout(form)
        self.status = QLabel("请选择微信用户并连接")
        self.progress = QProgressBar()
        self.progress.setVisible(False)
        layout.addWidget(self.status)
        layout.addWidget(self.progress)
        self.export_button = QPushButton("导出 JSON")
        self.export_button.clicked.connect(self._export)
        self.export_button.setEnabled(False)
        layout.addWidget(self.export_button)
        self.setCentralWidget(root)

        self._conversations: list[tuple[str, str]] = []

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

    def _filter_conversations(self) -> None:
        query = self.conversation_search.text().strip().casefold()
        self.conversation_combo.clear()
        for name, conversation_id in self._conversations:
            if not query or query in name.casefold() or query in conversation_id.casefold():
                self.conversation_combo.addItem(name, conversation_id)
        self.export_button.setEnabled(self.source is not None and self.conversation_combo.count() > 0)

    def _browse_output(self) -> None:
        path, _ = QFileDialog.getSaveFileName(self, "导出 JSON", "", "JSON files (*.json)")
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
