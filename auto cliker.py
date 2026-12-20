import sys, threading, time
from PyQt6.QtCore import Qt, pyqtSignal, QObject
from PyQt6.QtWidgets import (
    QApplication, QWidget, QVBoxLayout, QHBoxLayout,
    QLabel, QPushButton, QDoubleSpinBox, QComboBox, QCheckBox, QListWidget
)
from pynput.mouse import Button, Controller as MouseController
from pynput.keyboard import Key, KeyCode, Controller as KeyboardController, Listener


class KeySignals(QObject):
    toggle = pyqtSignal()
    target_captured = pyqtSignal(object, str)


class AutoClickerApp(QWidget):
    def __init__(self):
        super().__init__()
        self.mouse = MouseController()
        self.keyboard = KeyboardController()
        self.active = False
        self.running = True
        self.is_holding = False
        self.waiting_for_key = False
        self.delay = 0.05
        self.mode = "click"
        self.targets = [("mouse", Button.left, "Мышь: ЛКМ")]
        self.signals = KeySignals()
        self.signals.toggle.connect(self.toggle_action)
        self.signals.target_captured.connect(self.add_keyboard_target)
        self.init_ui()
        self.refresh_list()
        threading.Thread(target=self.action_loop, daemon=True).start()
        self.listener = Listener(on_press=self.on_press)
        self.listener.start()

    def init_ui(self):
        self.setWindowTitle("Мульти-Автокликер")
        self.setFixedSize(360, 440)
        self.setWindowFlags(Qt.WindowType.WindowStaysOnTopHint)
        self.setStyleSheet(
            "QWidget { background: #1e1e2e; color: #cdd6f4; font-family: 'Segoe UI'; font-size: 13px; }"
            "QDoubleSpinBox, QComboBox, QListWidget { background: #313244; border: 1px solid #45475a; border-radius: 6px; padding: 4px 8px; }"
            "QPushButton { background: #45475a; border-radius: 6px; padding: 6px 10px; font-weight: bold; }"
            "QPushButton:hover { background: #585b70; }"
        )
        layout = QVBoxLayout(self)
        layout.setSpacing(10)

        self.status_label = QLabel("Статус: ВЫКЛ (клавиша «ъ»)")
        self.status_label.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.status_label.setStyleSheet("background: #313244; color: #f38ba8; font-weight: bold; padding: 8px; border-radius: 6px; font-size: 14px;")
        layout.addWidget(self.status_label)

        mode_row = QHBoxLayout()
        mode_row.addWidget(QLabel("Режим:"))
        self.mode_combo = QComboBox()
        self.mode_combo.addItems(["Многократные нажатия", "Зажатие (удержание)"])
        self.mode_combo.currentIndexChanged.connect(self.update_mode)
        mode_row.addWidget(self.mode_combo)
        layout.addLayout(mode_row)

        mouse_row = QHBoxLayout()
        self.mouse_combo = QComboBox()
        self.mouse_combo.addItems(["Левая (ЛКМ)", "Правая (ПКМ)", "Средняя (СКМ)"])
        mouse_row.addWidget(self.mouse_combo)
        add_m_btn = QPushButton("+ Мышь")
        add_m_btn.clicked.connect(self.add_mouse_target)
        mouse_row.addWidget(add_m_btn)
        layout.addLayout(mouse_row)

        self.add_key_btn = QPushButton("+ Добавить клавишу с клавиатуры")
        self.add_key_btn.clicked.connect(self.start_key_capture)
        layout.addWidget(self.add_key_btn)

        layout.addWidget(QLabel("Активные цели (работают вместе):"))
        self.target_list = QListWidget()
        self.target_list.setFixedHeight(110)
        layout.addWidget(self.target_list)

        ctrl_row = QHBoxLayout()
        del_btn = QPushButton("Удалить выбранную")
        del_btn.clicked.connect(self.remove_selected)
        ctrl_row.addWidget(del_btn)
        clr_btn = QPushButton("Очистить всё")
        clr_btn.clicked.connect(self.clear_targets)
        ctrl_row.addWidget(clr_btn)
        layout.addLayout(ctrl_row)

        delay_row = QHBoxLayout()
        delay_row.addWidget(QLabel("Пауза между циклами (сек):"))
        self.delay_spin = QDoubleSpinBox()
        self.delay_spin.setRange(0.01, 60.0)
        self.delay_spin.setSingleStep(0.01)
        self.delay_spin.setValue(self.delay)
        self.delay_spin.valueChanged.connect(lambda v: setattr(self, "delay", v))
        delay_row.addWidget(self.delay_spin)
        layout.addLayout(delay_row)

        self.top_cb = QCheckBox("Закрепить поверх всех окон")
        self.top_cb.setChecked(True)
        self.top_cb.toggled.connect(self.toggle_on_top)
        layout.addWidget(self.top_cb)

        self.toggle_btn = QPushButton("Запустить (ъ)")
        self.toggle_btn.setStyleSheet("background: #89b4fa; color: #11111b; font-size: 14px; padding: 10px;")
        self.toggle_btn.clicked.connect(self.toggle_action)
        layout.addWidget(self.toggle_btn)

    def refresh_list(self):
        self.target_list.clear()
        for _, _, label in self.targets:
            self.target_list.addItem(label)

    def add_mouse_target(self):
        if self.active:
            self.toggle_action()
        btns = [(Button.left, "Мышь: ЛКМ"), (Button.right, "Мышь: ПКМ"), (Button.middle, "Мышь: СКМ")]
        btn, label = btns[self.mouse_combo.currentIndex()]
        if not any(t[0] == "mouse" and t[1] == btn for t in self.targets):
            self.targets.append(("mouse", btn, label))
            self.refresh_list()

    def start_key_capture(self):
        if self.active:
            self.toggle_action()
        self.waiting_for_key = True
        self.add_key_btn.setText("Нажмите любую клавишу...")
        self.add_key_btn.setStyleSheet("background: #f9e2af; color: #11111b;")

    def add_keyboard_target(self, key, name):
        self.waiting_for_key = False
        self.add_key_btn.setText("+ Добавить клавишу с клавиатуры")
        self.add_key_btn.setStyleSheet("")
        if not any(t[0] == "keyboard" and t[1] == key for t in self.targets):
            self.targets.append(("keyboard", key, f"Клавиша: {name}"))
            self.refresh_list()

    def remove_selected(self):
        if self.active:
            self.toggle_action()
        row = self.target_list.currentRow()
        if 0 <= row < len(self.targets):
            self.targets.pop(row)
            self.refresh_list()

    def clear_targets(self):
        if self.active:
            self.toggle_action()
        self.targets.clear()
        self.refresh_list()

    def release_all(self):
        if self.is_holding:
            for dev, obj, _ in self.targets:
                self.mouse.release(obj) if dev == "mouse" else self.keyboard.release(obj)
            self.is_holding = False

    def update_mode(self, idx):
        if self.active:
            self.toggle_action()
        self.mode = "click" if idx == 0 else "hold"
        self.delay_spin.setEnabled(self.mode == "click")

    def toggle_on_top(self, checked):
        self.setWindowFlag(Qt.WindowType.WindowStaysOnTopHint, checked)
        self.show()

    def toggle_action(self):
        if self.waiting_for_key or (not self.active and not self.targets):
            return
        self.active = not self.active
        if self.active:
            st = "ЗАЖАТО" if self.mode == "hold" else "ВКЛ"
            self.status_label.setText(f"Статус: {st} ({len(self.targets)} шт.) [ъ]")
            self.status_label.setStyleSheet("background: #313244; color: #a6e3a1; font-weight: bold; padding: 8px; border-radius: 6px; font-size: 14px;")
            self.toggle_btn.setText("Остановить (ъ)")
            self.toggle_btn.setStyleSheet("background: #f38ba8; color: #11111b; font-size: 14px; padding: 10px;")
        else:
            self.release_all()
            self.status_label.setText("Статус: ВЫКЛ (клавиша «ъ»)")
            self.status_label.setStyleSheet("background: #313244; color: #f38ba8; font-weight: bold; padding: 8px; border-radius: 6px; font-size: 14px;")
            self.toggle_btn.setText("Запустить (ъ)")
            self.toggle_btn.setStyleSheet("background: #89b4fa; color: #11111b; font-size: 14px; padding: 10px;")

    def action_loop(self):
        while self.running:
            if self.active and self.targets:
                items = list(self.targets)
                if self.mode == "click":
                    for dev, obj, _ in items:
                        if dev == "mouse":
                            self.mouse.click(obj, 1)
                        else:
                            self.keyboard.press(obj)
                            self.keyboard.release(obj)
                    time.sleep(self.delay)
                elif self.mode == "hold":
                    if not self.is_holding:
                        for dev, obj, _ in items:
                            self.mouse.press(obj) if dev == "mouse" else self.keyboard.press(obj)
                        self.is_holding = True
                    time.sleep(0.05)
            else:
                self.release_all()
                time.sleep(0.05)

    def on_press(self, key):
        char = getattr(key, "char", None)
        is_hotkey = bool(char and char.lower() in ("ъ", "]"))
        if self.waiting_for_key:
            if not is_hotkey:
                name = (key.char.upper() if key.char else f"Code({key.vk})") if isinstance(key, KeyCode) else (key.name.title() if isinstance(key, Key) else str(key))
                self.signals.target_captured.emit(key, name)
            return
        if is_hotkey:
            self.signals.toggle.emit()

    def closeEvent(self, event):
        self.active = False
        self.running = False
        self.release_all()
        self.listener.stop()
        event.accept()


app = QApplication(sys.argv)
window = AutoClickerApp()
window.show()
sys.exit(app.exec())
