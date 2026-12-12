"""Local diagnostic export dialog."""

from __future__ import annotations

import logging
from pathlib import Path

from PySide6.QtCore import Qt, QUrl
from PySide6.QtGui import QDesktopServices
from PySide6.QtWidgets import (
    QApplication,
    QCheckBox,
    QDialog,
    QFileDialog,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QMessageBox,
    QPushButton,
    QVBoxLayout,
)

from .. import diagpackage

log = logging.getLogger(__name__)


def _format_size(size: int) -> str:
    if size < 1024:
        return f"{size} B"
    if size < 1024 * 1024:
        return f"{size / 1024:.1f} KB"
    return f"{size / (1024 * 1024):.2f} MB"


class DiagExportDialog(QDialog):
    """Export a report from Settings without sending it."""

    def __init__(self, settings, parent=None, *, home: Path | None = None):
        super().__init__(parent)
        self._settings = settings
        self._home = home
        self.last_result: dict | None = None

        self.setWindowTitle("导出诊断日志")
        self.setMinimumWidth(480)

        root = QVBoxLayout(self)
        root.setContentsMargins(18, 16, 18, 16)
        root.setSpacing(12)

        intro = QLabel(
            "将最近的运行日志、崩溃日志、系统信息和自动截图打包为一个 zip 文件，方便反馈 Bug。\n"
            "• 只保存在本机，不会自动上传。\n"
            "• 日志已自动脱敏（去掉游戏账号、电脑用户名和计算机名），不包含设置文件和匿名编号。"
        )
        intro.setWordWrap(True)
        root.addWidget(intro)

        self.chk_screenshots = QCheckBox("包含最近截图（最多 10 张，可能含玩家昵称）")
        self.chk_screenshots.setChecked(True)
        root.addWidget(self.chk_screenshots)

        path_label = QLabel("保存位置")
        root.addWidget(path_label)

        path_row = QHBoxLayout()
        path_row.setSpacing(8)
        default_path = diagpackage.default_dir() / diagpackage.default_filename()
        self.path_edit = QLineEdit(str(default_path))
        self.btn_browse = QPushButton("选择位置…")
        self.btn_browse.clicked.connect(self._choose_path)
        path_row.addWidget(self.path_edit, 1)
        path_row.addWidget(self.btn_browse)
        root.addLayout(path_row)

        btn_row = QHBoxLayout()
        btn_row.setSpacing(8)
        btn_row.addStretch(1)
        self.btn_cancel = QPushButton("取消")
        self.btn_cancel.clicked.connect(self.reject)
        self.btn_export = QPushButton("导出")
        self.btn_export.setDefault(True)
        self.btn_export.clicked.connect(self._do_export)
        btn_row.addWidget(self.btn_cancel)
        btn_row.addWidget(self.btn_export)
        root.addLayout(btn_row)

    def _choose_path(self) -> None:
        current = self.path_edit.text().strip() or str(diagpackage.default_dir() / diagpackage.default_filename())
        chosen, _ = QFileDialog.getSaveFileName(
            self,
            "选择诊断包保存位置",
            current,
            "ZIP 压缩包 (*.zip)",
        )
        if not chosen:
            return
        if not chosen.lower().endswith(".zip"):
            chosen += ".zip"
        self.path_edit.setText(chosen)

    def _set_busy(self, busy: bool) -> None:
        for widget in (self.chk_screenshots, self.path_edit, self.btn_browse, self.btn_cancel, self.btn_export):
            widget.setEnabled(not busy)

    def _do_export(self) -> None:
        raw_path = self.path_edit.text().strip()
        if not raw_path:
            QMessageBox.warning(self, "导出诊断日志", "请先选择保存路径。")
            return
        dest = Path(raw_path)
        if dest.exists() and dest.is_dir():
            dest = dest / diagpackage.default_filename()
        elif dest.suffix.lower() != ".zip":
            dest = Path(str(dest) + ".zip")
        self.path_edit.setText(str(dest))
        if dest.exists() and QMessageBox.question(
            self, "确认覆盖", f"{dest.name} 已存在，是否覆盖？",
            QMessageBox.Yes | QMessageBox.No, QMessageBox.No,
        ) != QMessageBox.Yes:
            return

        self._set_busy(True)
        QApplication.setOverrideCursor(Qt.WaitCursor)
        QApplication.processEvents()
        try:
            result = diagpackage.build(
                dest,
                self._settings,
                home=self._home,
                include_screenshots=self.chk_screenshots.isChecked(),
            )
        except Exception as e:
            log.warning("导出诊断包失败：%s", e)
            error = str(e)
        else:
            error = None
        finally:
            QApplication.restoreOverrideCursor()
            self._set_busy(False)

        if error is not None:
            QMessageBox.warning(self, "导出诊断日志", f"导出失败：{error}")
            return
        self.last_result = result
        self._show_success(result)
        self.accept()

    def _show_success(self, result: dict) -> None:
        zip_path = Path(result["path"])
        lines = [
            "诊断日志已导出到本机：",
            str(zip_path),
            "",
            f"文件大小：{_format_size(result['size'])}",
            f"包含内容：{result['log_files']} 个日志文件，{result['screenshots']} 张截图",
        ]
        warnings = result.get("warnings") or []
        if warnings:
            lines.append("")
            lines.append("提示：")
            lines.extend(f"• {w}" for w in warnings[:5])
        lines.extend([
            "",
            "可将「复制反馈摘要」的内容粘贴到官网「补充说明」，或检查隐私后在「助手日志包」中手动选择 ZIP。导出不会自动上传。",
        ])

        box = QMessageBox(QMessageBox.Information, "导出成功", "\n".join(lines), parent=self)
        box.setDetailedText(result["summary"])
        btn_copy = box.addButton("复制反馈摘要", QMessageBox.ActionRole)
        btn_open = box.addButton("打开所在文件夹", QMessageBox.ActionRole)
        box.addButton("关闭", QMessageBox.AcceptRole)
        box.exec()
        if box.clickedButton() == btn_copy:
            QApplication.clipboard().setText(result["summary"])
        elif box.clickedButton() == btn_open:
            QDesktopServices.openUrl(QUrl.fromLocalFile(str(zip_path.parent)))
