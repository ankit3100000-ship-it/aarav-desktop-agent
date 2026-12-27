"""Memory, settings and save-confirmation windows."""

from datetime import datetime
from pathlib import Path

from PySide6.QtCore import Qt
from PySide6.QtWidgets import (
    QCheckBox,
    QComboBox,
    QDialog,
    QDialogButtonBox,
    QDoubleSpinBox,
    QFormLayout,
    QHBoxLayout,
    QInputDialog,
    QLabel,
    QLineEdit,
    QListWidget,
    QListWidgetItem,
    QMessageBox,
    QPushButton,
    QVBoxLayout,
    QWidget,
)

from aarav.core.preferences import Preferences
from aarav.memory.memory_manager import CATEGORIES, MemoryManager, MemoryRefused
from aarav.tools.web_search import KEY


def confirm_and_save(parent: QWidget, memory: MemoryManager, text: str = "") -> bool:
    """Show the text, let the user correct it, and save only if they press OK."""
    text, accepted = QInputDialog.getMultiLineText(
        parent, "Save to memory", "Check the text, then press OK to save it:", text
    )
    if not accepted:
        return False
    try:
        if not memory.save(text):
            QMessageBox.information(parent, "Memory", "This was already saved.")
        return True
    except MemoryRefused as exc:
        QMessageBox.warning(parent, "Not saved", str(exc))
        return False


class WebKeyDialog(QDialog):
    """Asks for the key. key is the new one, or "" to delete the saved one."""

    def __init__(self, parent: QWidget, saved: bool) -> None:
        super().__init__(parent)
        self.setWindowTitle("Web search key")
        self.setMinimumWidth(480)
        self.key = ""
        text = QLabel(
            "Poora internet khojne ke liye apni free Tavily key yahan daaliye. Key yahan banti hai: "
            '<a href="https://app.tavily.com">app.tavily.com</a><br><br>'
            "<b>Card mat jodiye</b>, tabhi ye free rahega (mahine ke 1,000 sawaal).<br>"
            "Aapka sawaal Tavily ko jaata hai. Wo uske kuch hisse apni service sudharne mein istemaal kar sakta hai "
            "aur doosri search company ko bhej sakta hai. Isliye niji baat sawaal mein mat likhiye. Aapki awaaz, "
            "yaadein, files aur private chat kabhi nahi bheji jaati.<br><br>"
            "Key sirf is laptop ke Windows Credential Manager mein rahegi."
        )
        text.setWordWrap(True)
        text.setOpenExternalLinks(True)
        self._field = QLineEdit()
        self._field.setEchoMode(QLineEdit.EchoMode.Password)
        self._field.setPlaceholderText("Key saved. Paste a new one to replace it." if saved else "Paste the key here")
        self._problem = QLabel()
        buttons = QDialogButtonBox(QDialogButtonBox.StandardButton.Save | QDialogButtonBox.StandardButton.Cancel)
        buttons.accepted.connect(self._save)
        buttons.rejected.connect(self.reject)
        if saved:
            delete = buttons.addButton("Delete key", QDialogButtonBox.ButtonRole.DestructiveRole)
            delete.clicked.connect(self.accept)
        layout = QVBoxLayout(self)
        for widget in (text, self._field, self._problem, buttons):
            layout.addWidget(widget)

    def _save(self) -> None:
        key = self._field.text().strip()
        if KEY.fullmatch(key):
            self.key = key
            self.accept()
        else:
            self._problem.setText("Ye poori key nahi lagti. Dobara copy karke paste kijiye.")


class MemoryDialog(QDialog):
    """See, add, change, delete and export memories. changed tells if a fresh chat is needed."""

    def __init__(self, parent: QWidget, memory: MemoryManager, export_dir: Path) -> None:
        super().__init__(parent)
        self.setWindowTitle("Memory")
        self.resize(560, 420)
        self.changed = False
        self._memory = memory
        self._export_dir = export_dir
        self._heading = QLabel()
        self._list = QListWidget()
        self._list.setWordWrap(True)
        self._list.itemDoubleClicked.connect(lambda _: self._edit())
        hint = QLabel(f"Types: {', '.join(CATEGORIES)}. Example: preference: I like tea")
        hint.setObjectName("muted")
        layout = QVBoxLayout(self)
        for widget in (self._heading, self._list, hint):
            layout.addWidget(widget)
        for row in (
            (("Add", self._add), ("Edit", self._edit), ("Delete", self._delete)),
            (
                ("Delete all", self._delete_all),
                ("Export", self._export),
                ("Switch profile", self._switch),
                ("Close", self.accept),
            ),
        ):
            buttons = QHBoxLayout()
            for label, action in row:
                button = QPushButton(label)
                button.setAutoDefault(False)
                button.clicked.connect(lambda _=False, run=action: run())
                buttons.addWidget(button)
            layout.addLayout(buttons)
        self._refresh()

    def _refresh(self) -> None:
        memories = self._memory.all()
        self._heading.setText(f"Profile: {self._memory.profile}  |  {len(memories)} saved")
        self._list.clear()
        for memory in memories:
            item = QListWidgetItem(f"{memory.content}   [{memory.category}]")
            item.setData(Qt.ItemDataRole.UserRole, memory)
            self._list.addItem(item)

    def _selected(self):
        item = self._list.currentItem()
        if item is None:
            QMessageBox.information(self, "Memory", "Select a memory in the list first.")
            return None
        return item.data(Qt.ItemDataRole.UserRole)

    def _add(self) -> None:
        if confirm_and_save(self, self._memory):
            self._refresh()

    def _edit(self) -> None:
        if (memory := self._selected()) is None:
            return
        text, accepted = QInputDialog.getMultiLineText(
            self, "Edit memory", "New text:", memory.content
        )
        if not accepted:
            return
        try:
            if self._memory.edit(memory.id, text):
                self.changed = True
            else:
                QMessageBox.information(self, "Memory", "The same text is already saved.")
        except MemoryRefused as exc:
            QMessageBox.warning(self, "Not saved", str(exc))
        self._refresh()

    def _delete(self) -> None:
        memory = self._selected()
        if memory and _sure(self, f'Permanently delete "{memory.content}"?'):
            self.changed |= self._memory.forget(memory.id)
            self._refresh()

    def _delete_all(self) -> None:
        count = len(self._memory.all())
        if count and _sure(self, f"Permanently delete all {count} memories of this profile?"):
            self._memory.forget_all()
            self.changed = True
            self._refresh()

    def _export(self) -> None:
        name = f"aarav-memory-{self._memory.profile}-{datetime.now():%Y%m%d-%H%M%S}.json"
        try:
            self._memory.export(self._export_dir / name)
        except MemoryRefused as exc:
            QMessageBox.warning(self, "Export", str(exc))
            return
        QMessageBox.information(
            self, "Export", f"Saved to {self._export_dir / name}\n\nThis file is not encrypted."
        )

    def _switch(self) -> None:
        name, accepted = QInputDialog.getText(self, "Switch profile", "Profile name:")
        if not accepted:
            return
        try:
            self._memory.switch_profile(name)
        except MemoryRefused as exc:
            QMessageBox.warning(self, "Profile", str(exc))
            return
        self.changed = True
        self._refresh()


class SettingsDialog(QDialog):
    def __init__(self, parent: QWidget, preferences: Preferences, model: str, models: list[str]):
        super().__init__(parent)
        self.setWindowTitle("Settings")
        self._model = QComboBox()
        self._model.addItems(models or [model])
        self._model.setCurrentText(model)
        self._speed = QDoubleSpinBox(minimum=0.7, maximum=1.5, singleStep=0.1, decimals=1)
        self._speed.setValue(preferences.speech_speed)
        self._tray = QCheckBox("Keep AARAV in the tray when the window is closed")
        self._tray.setChecked(preferences.keep_in_tray)
        self._character = QCheckBox("Show the AARAV character")
        self._character.setChecked(preferences.show_character)
        form = QFormLayout(self)
        form.addRow("AI model", self._model)
        form.addRow("Speech speed", self._speed)
        form.addRow(self._character)
        form.addRow(self._tray)
        buttons = QDialogButtonBox(
            QDialogButtonBox.StandardButton.Save | QDialogButtonBox.StandardButton.Cancel
        )
        buttons.accepted.connect(self.accept)
        buttons.rejected.connect(self.reject)
        form.addRow(buttons)

    def apply_to(self, preferences: Preferences) -> None:
        preferences.model = self._model.currentText()
        preferences.speech_speed = round(self._speed.value(), 1)
        preferences.show_character = self._character.isChecked()
        preferences.keep_in_tray = self._tray.isChecked()


def _sure(parent: QWidget, question: str) -> bool:
    answer = QMessageBox.question(parent, "Are you sure?", question)
    return answer == QMessageBox.StandardButton.Yes
