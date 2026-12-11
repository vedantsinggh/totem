from __future__ import annotations

from PySide6.QtWidgets import QDialog, QLineEdit, QWidget

from totem.ui.components.basics import Button, hbox, label, vbox


class TextPromptDialog(QDialog):
    """Minimal single-field dialog (name a collection, rename an item…)."""

    def __init__(self, title: str, prompt: str, text: str = "", *, ok_text: str = "Create", parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.setWindowTitle(title)
        self.setModal(True)
        self.setMinimumWidth(400)
        self.field = QLineEdit(text)
        self.field.selectAll()
        self.field.textChanged.connect(lambda t: self.ok.setEnabled(bool(t.strip())))
        self.ok = Button(ok_text, "primary", on_click=self.accept)
        self.ok.setDefault(True)
        self.ok.setEnabled(bool(text.strip()))
        cancel = Button("Cancel", "ghost", on_click=self.reject)
        self.setLayout(
            vbox(label(title, "h2"), label(prompt, "muted", wrap=True), 4, self.field, 8,
                 hbox(None, cancel, self.ok, spacing=8), spacing=8, margins=(20, 18, 20, 16))
        )

    @classmethod
    def ask(cls, parent: QWidget, title: str, prompt: str, text: str = "", ok_text: str = "Create") -> str | None:
        dialog = cls(title, prompt, text, ok_text=ok_text, parent=parent)
        if dialog.exec() == QDialog.DialogCode.Accepted:
            value = dialog.field.text().strip()
            return value or None
        return None
