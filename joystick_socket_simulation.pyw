import sys
import socket
import time
import json
from PyQt5.QtWidgets import (QApplication, QMainWindow, QWidget, QVBoxLayout, 
                             QHBoxLayout, QLabel, QPushButton, QSlider, QSpinBox,
                             QGroupBox, QGridLayout, QTextEdit, QLineEdit, QMessageBox,
                             QCheckBox, QComboBox, QTabWidget, QProgressBar, QFrame)
from PyQt5.QtCore import QTimer, QThread, pyqtSignal, Qt
from PyQt5.QtGui import QFont, QPalette, QColor, QIcon
import random

class JoystickSimulator(QMainWindow):
    def __init__(self):
        super().__init__()
        self.setWindowTitle("🎮 Joystick Simülatörü - PTZ Controller")
        self.setGeometry(100, 100, 1200, 800)
        
        # UDP ayarları
        self.target_ip = "192.168.1.36"
        self.target_port = 1259
        self.udp_socket = None
        self.is_connected = False
        
        # Joystick değerleri
        self.joystick_x = 0
        self.joystick_y = 0
        self.zoom_level = 0
        self.position_speed = 25
        self.previous_speed = 25  # Position Speed değişikliklerini takip etmek için
        
        # Otomatik gönderim
        self.auto_send = False
        self.auto_send_interval = 100  # ms
        
        # UI oluştur
        self.init_ui()
        
        # Timer'lar
        self.auto_timer = QTimer()
        self.auto_timer.timeout.connect(self.auto_send_data)
        
        # Bağlantı durumu
        self.connection_timer = QTimer()
        self.connection_timer.timeout.connect(self.check_connection)
        self.connection_timer.start(1000)
        
    def init_ui(self):
        # Ana widget
        central_widget = QWidget()
        self.setCentralWidget(central_widget)
        
        # Ana layout
        main_layout = QHBoxLayout(central_widget)
        
        # Sol panel - Joystick kontrolleri
        left_panel = self.create_joystick_panel()
        main_layout.addWidget(left_panel, 2)
        
        # Orta panel - Butonlar ve ayarlar
        center_panel = self.create_buttons_panel()
        main_layout.addWidget(center_panel, 1)
        
        # Sağ panel - Log ve durum
        right_panel = self.create_status_panel()
        main_layout.addWidget(right_panel, 1)
        
        # Stil uygula
        self.apply_styles()
        
    def create_joystick_panel(self):
        panel = QGroupBox("🎮 Joystick Kontrolleri")
        layout = QVBoxLayout(panel)
        
        # Joystick X ekseni
        x_group = QGroupBox("X Ekseni (Pan)")
        x_layout = QVBoxLayout(x_group)
        
        self.x_slider = QSlider(Qt.Horizontal)
        self.x_slider.setRange(-24, 24)  # x max = 24, y max = 20
        self.x_slider.setValue(0)
        self.x_slider.valueChanged.connect(self.on_x_changed)
        
        self.x_value_label = QLabel("X: 0")
        self.x_value_label.setAlignment(Qt.AlignCenter)
        self.x_value_label.setFont(QFont("Arial", 12, QFont.Bold))
        
        x_layout.addWidget(self.x_slider)
        x_layout.addWidget(self.x_value_label)
        layout.addWidget(x_group)
        
        # Joystick Y ekseni
        y_group = QGroupBox("Y Ekseni (Tilt)")
        y_layout = QVBoxLayout(y_group)
        
        self.y_slider = QSlider(Qt.Vertical)
        self.y_slider.setRange(-20, 20)  # x max = 24, y max = 20
        self.y_slider.setValue(0)
        self.y_slider.valueChanged.connect(self.on_y_changed)
        
        self.y_value_label = QLabel("Y: 0")
        self.y_value_label.setAlignment(Qt.AlignCenter)
        self.y_value_label.setFont(QFont("Arial", 12, QFont.Bold))
        
        y_layout.addWidget(self.y_slider)
        y_layout.addWidget(self.y_value_label)
        layout.addWidget(y_group)
        
        # Zoom kontrolü
        zoom_group = QGroupBox("🔍 Zoom Kontrolü")
        zoom_layout = QVBoxLayout(zoom_group)
        
        self.zoom_combo = QComboBox()
        for i in range(17):
            self.zoom_combo.addItem(f"Zoom {i}")
        self.zoom_combo.currentIndexChanged.connect(self.on_zoom_changed)
        
        zoom_layout.addWidget(self.zoom_combo)
        layout.addWidget(zoom_group)
        
        # Position Speed
        speed_group = QGroupBox("⚡ Position Speed")
        speed_layout = QVBoxLayout(speed_group)
        
        # Speed değeri gösterimi
        self.speed_label = QLabel("Speed: 25")
        self.speed_label.setAlignment(Qt.AlignCenter)
        self.speed_label.setFont(QFont("Arial", 12, QFont.Bold))
        speed_layout.addWidget(self.speed_label)
        
        # Speed + ve - butonları
        speed_buttons_layout = QHBoxLayout()
        
        self.speed_minus_btn = QPushButton("🔍 FOCUS--")
        self.speed_minus_btn.clicked.connect(self.decrease_speed)
        speed_buttons_layout.addWidget(self.speed_minus_btn)
        
        self.speed_plus_btn = QPushButton("🔍 FOCUS++")
        self.speed_plus_btn.clicked.connect(self.increase_speed)
        speed_buttons_layout.addWidget(self.speed_plus_btn)
        
        speed_layout.addLayout(speed_buttons_layout)
        layout.addWidget(speed_group)
        
        # Hızlı test butonları
        test_group = QGroupBox("🧪 Hızlı Test")
        test_layout = QGridLayout(test_group)
        
        test_buttons = [
            ("Merkez", lambda: self.center_joystick()),
            ("Sol", lambda: self.move_left()),
            ("Sağ", lambda: self.move_right()),
            ("Yukarı", lambda: self.move_up()),
            ("Aşağı", lambda: self.move_down()),
            ("Zoom Max", lambda: self.zoom_max()),
            ("Zoom Min", lambda: self.zoom_min()),
        ]
        
        for i, (text, func) in enumerate(test_buttons):
            btn = QPushButton(text)
            btn.clicked.connect(func)
            test_layout.addWidget(btn, i // 3, i % 3)
        
        layout.addWidget(test_group)
        
        return panel
        
    def create_buttons_panel(self):
        panel = QGroupBox("🔘 Buton Kontrolleri")
        layout = QVBoxLayout(panel)
        
        # Ana butonlar
        main_buttons_group = QGroupBox("Ana Butonlar")
        main_layout = QGridLayout(main_buttons_group)
        
        self.buttons = {}
        button_configs = [
            ("ENTER", "81 09 06 06 FF", "🎯"),
            ("WB", "81 01 04 35 05 FF", "⚪"),
            ("FOCUS--", "81 01 04 08 03 FF", "🔍-"),
            ("FOCUS++", "81 01 04 08 02 FF", "🔍+"),
            ("BLC", "81 01 04 33 02 FF", "🌙"),
            ("One Push WB", "81 01 04 38 04 FF", "⚡"),
            ("Auto/Manual", "81 01 04 38 02 FF", "🔄"),
            ("EXPOSURE", "81 09 04 39 FF", "📸"),
            ("One Push AF", "81 01 04 18 01 FF", "🎯"),
        ]
        
        for i, (text, command, icon) in enumerate(button_configs):
            btn = QPushButton(f"{icon} {text}")
            btn.setProperty("command", command)
            btn.clicked.connect(lambda checked, cmd=command: self.send_button_command(cmd))
            main_layout.addWidget(btn, i // 3, i % 3)
            self.buttons[text] = btn
        
        layout.addWidget(main_buttons_group)
        
        # Preset/Call butonları
        preset_group = QGroupBox("💾 Preset/Call")
        preset_layout = QGridLayout(preset_group)
        
        for i in range(10):
            preset_btn = QPushButton(f"Preset {i}")
            preset_btn.clicked.connect(lambda checked, num=i: self.send_preset_command(1, num))
            preset_layout.addWidget(preset_btn, i // 5, i % 5)
            
            call_btn = QPushButton(f"Call {i}")
            call_btn.clicked.connect(lambda checked, num=i: self.send_preset_command(2, num))
            preset_layout.addWidget(call_btn, (i // 5) + 2, i % 5)
        
        layout.addWidget(preset_group)
        
        # Reset butonu
        reset_btn = QPushButton("🔄 Reset")
        reset_btn.clicked.connect(lambda: self.send_preset_command(0, 0))
        layout.addWidget(reset_btn)
        
        return panel
        
    def create_status_panel(self):
        panel = QGroupBox("📊 Durum ve Log")
        layout = QVBoxLayout(panel)
        
        # Bağlantı ayarları
        connection_group = QGroupBox("🔌 Bağlantı Ayarları")
        connection_layout = QGridLayout(connection_group)
        
        connection_layout.addWidget(QLabel("IP:"), 0, 0)
        self.ip_input = QLineEdit(self.target_ip)
        connection_layout.addWidget(self.ip_input, 0, 1)
        
        connection_layout.addWidget(QLabel("Port:"), 1, 0)
        self.port_input = QLineEdit(str(self.target_port))
        connection_layout.addWidget(self.port_input, 1, 1)
        
        self.connect_btn = QPushButton("🔌 Bağlan")
        self.connect_btn.clicked.connect(self.toggle_connection)
        connection_layout.addWidget(self.connect_btn, 2, 0, 1, 2)
        
        layout.addWidget(connection_group)
        
        # Otomatik gönderim
        auto_group = QGroupBox("🤖 Otomatik Gönderim")
        auto_layout = QVBoxLayout(auto_group)
        
        self.auto_checkbox = QCheckBox("Otomatik veri gönder")
        self.auto_checkbox.toggled.connect(self.toggle_auto_send)
        auto_layout.addWidget(self.auto_checkbox)
        
        interval_layout = QHBoxLayout()
        interval_layout.addWidget(QLabel("Interval (ms):"))
        self.interval_spinbox = QSpinBox()
        self.interval_spinbox.setRange(50, 1000)
        self.interval_spinbox.setValue(100)
        self.interval_spinbox.valueChanged.connect(self.on_interval_changed)
        interval_layout.addWidget(self.interval_spinbox)
        auto_layout.addLayout(interval_layout)
        
        layout.addWidget(auto_group)
        
        # Durum göstergeleri
        status_group = QGroupBox("📈 Durum")
        status_layout = QVBoxLayout(status_group)
        
        self.connection_status = QLabel("❌ Bağlantı yok")
        self.connection_status.setStyleSheet("color: red; font-weight: bold;")
        status_layout.addWidget(self.connection_status)
        
        self.packet_count = QLabel("Paket sayısı: 0")
        status_layout.addWidget(self.packet_count)
        
        self.last_sent = QLabel("Son gönderilen: -")
        status_layout.addWidget(self.last_sent)
        
        layout.addWidget(status_group)
        
        # Log
        log_group = QGroupBox("📝 Log")
        log_layout = QVBoxLayout(log_group)
        
        self.log_text = QTextEdit()
        self.log_text.setMaximumHeight(200)
        self.log_text.setReadOnly(True)
        log_layout.addWidget(self.log_text)
        
        clear_log_btn = QPushButton("🗑️ Log Temizle")
        clear_log_btn.clicked.connect(self.log_text.clear)
        log_layout.addWidget(clear_log_btn)
        
        layout.addWidget(log_group)
        
        return panel
        
    def apply_styles(self):
        # Modern stil
        self.setStyleSheet("""
            QMainWindow {
                background-color: #f0f0f0;
            }
            QGroupBox {
                font-weight: bold;
                border: 2px solid #cccccc;
                border-radius: 5px;
                margin-top: 1ex;
                padding-top: 10px;
            }
            QGroupBox::title {
                subcontrol-origin: margin;
                left: 10px;
                padding: 0 5px 0 5px;
            }
            QPushButton {
                background-color: #4CAF50;
                border: none;
                color: white;
                padding: 8px 16px;
                text-align: center;
                font-size: 12px;
                margin: 4px 2px;
                border-radius: 4px;
            }
            QPushButton:hover {
                background-color: #45a049;
            }
            QPushButton:pressed {
                background-color: #3d8b40;
            }
            QSlider::groove:horizontal {
                border: 1px solid #999999;
                height: 8px;
                background: #ffffff;
                margin: 2px 0;
                border-radius: 4px;
            }
            QSlider::handle:horizontal {
                background: #4CAF50;
                border: 1px solid #5c5c5c;
                width: 18px;
                margin: -2px 0;
                border-radius: 9px;
            }
            QSlider::groove:vertical {
                border: 1px solid #999999;
                width: 8px;
                background: #ffffff;
                margin: 0 2px;
                border-radius: 4px;
            }
            QSlider::handle:vertical {
                background: #4CAF50;
                border: 1px solid #5c5c5c;
                height: 18px;
                margin: 0 -2px;
                border-radius: 9px;
            }
            QTextEdit {
                border: 1px solid #cccccc;
                border-radius: 4px;
                background-color: #ffffff;
            }
            QLineEdit {
                border: 1px solid #cccccc;
                border-radius: 4px;
                padding: 4px;
            }
        """)
        
    def on_x_changed(self, value):
        self.joystick_x = value
        self.x_value_label.setText(f"X: {value}")
        
        # Anında komut gönder
        if self.is_connected:
            self.send_joystick_data()
        
        # Otomatik gönderim açıksa da gönder
        if self.auto_send:
            self.send_joystick_data()
            
    def on_y_changed(self, value):
        self.joystick_y = value
        self.y_value_label.setText(f"Y: {value}")
        
        # Anında komut gönder
        if self.is_connected:
            self.send_joystick_data()
        
        # Otomatik gönderim açıksa da gönder
        if self.auto_send:
            self.send_joystick_data()
            
    def on_zoom_changed(self, index):
        self.zoom_level = index
        
        # Zoom mapping'i hesapla ve ekrana bas
        # Tam olarak istediğiniz mapping:
        zoom_mapping = {
            0: 27, 1: 26, 2: 25, 3: 24, 4: 23, 5: 22, 6: 21, 7: 20,
            8: "00", 9: 30, 10: 31, 11: 32, 12: 33, 13: 34, 14: 35, 15: 36, 16: 37
        }
        
        zoom_byte = zoom_mapping.get(self.zoom_level, 27)
        command = f"81 01 04 07 {zoom_byte} FF"
        
        # Ekrana bas
        print(f"🔍 Zoom {self.zoom_level} seçildi -> Gönderilecek komut: {command}")
        self.log_message(f"🔍 Zoom {self.zoom_level} seçildi -> Komut: {command}")
        
        # Anında komut gönder
        if self.is_connected:
            self.send_zoom_data()
        
        # Otomatik gönderim açıksa da gönder
        if self.auto_send:
            self.send_zoom_data()
            
    def increase_speed(self):
        """Position Speed'i artır"""
        if self.position_speed < 50:
            self.position_speed += 1
            self.speed_label.setText(f"Speed: {self.position_speed}")
            
            # FOCUS++ komutu gönder
            if self.is_connected:
                self.send_focus_command(True)
        
    def decrease_speed(self):
        """Position Speed'i azalt"""
        if self.position_speed > 0:
            self.position_speed -= 1
            self.speed_label.setText(f"Speed: {self.position_speed}")
            
            # FOCUS-- komutu gönder
            if self.is_connected:
                self.send_focus_command(False)
        
    def send_focus_command(self, is_increase):
        """FOCUS++ veya FOCUS-- komutu gönder"""
        if not self.is_connected:
            return
            
        try:
            if is_increase:
                command = "81 01 04 08 02 FF"  # FOCUS++
                self.log_message(f"📤 FOCUS++ gönderildi (Speed: {self.position_speed})")
            else:
                command = "81 01 04 08 03 FF"  # FOCUS--
                self.log_message(f"📤 FOCUS-- gönderildi (Speed: {self.position_speed})")
                
            hex_bytes = bytes.fromhex(command.replace(" ", ""))
            self.udp_socket.sendto(hex_bytes, (self.target_ip, self.target_port))
            self.update_packet_count()
            
        except Exception as e:
            self.log_message(f"❌ FOCUS komutu gönderme hatası: {str(e)}")
        
    def center_joystick(self):
        self.x_slider.setValue(0)
        self.y_slider.setValue(0)
        
    def move_left(self):
        self.x_slider.setValue(-24)
        
    def move_right(self):
        self.x_slider.setValue(24)
        
    def move_up(self):
        self.y_slider.setValue(20)
        
    def move_down(self):
        self.y_slider.setValue(-20)
        
    def zoom_max(self):
        self.zoom_combo.setCurrentIndex(16)
        
    def zoom_min(self):
        self.zoom_combo.setCurrentIndex(0)
        
    def toggle_connection(self):
        if not self.is_connected:
            self.connect_to_target()
        else:
            self.disconnect_from_target()
            
    def connect_to_target(self):
        try:
            self.target_ip = self.ip_input.text()
            self.target_port = int(self.port_input.text())
            
            self.udp_socket = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
            self.is_connected = True
            
            self.connect_btn.setText("🔌 Bağlantıyı Kes")
            self.connection_status.setText("✅ Bağlandı")
            self.connection_status.setStyleSheet("color: green; font-weight: bold;")
            
            self.log_message(f"✅ {self.target_ip}:{self.target_port} adresine bağlandı")
            
        except Exception as e:
            QMessageBox.critical(self, "Bağlantı Hatası", f"Bağlantı kurulamadı: {str(e)}")
            self.log_message(f"❌ Bağlantı hatası: {str(e)}")
            
    def disconnect_from_target(self):
        if self.udp_socket:
            self.udp_socket.close()
            self.udp_socket = None
            
        self.is_connected = False
        self.connect_btn.setText("🔌 Bağlan")
        self.connection_status.setText("❌ Bağlantı yok")
        self.connection_status.setStyleSheet("color: red; font-weight: bold;")
        
        self.log_message("🔌 Bağlantı kesildi")
        
    def toggle_auto_send(self, enabled):
        self.auto_send = enabled
        if enabled:
            self.auto_timer.start(self.auto_send_interval)
            self.log_message("🤖 Otomatik gönderim başlatıldı")
        else:
            self.auto_timer.stop()
            self.log_message("🤖 Otomatik gönderim durduruldu")
            
    def on_interval_changed(self, value):
        self.auto_send_interval = value
        if self.auto_send:
            self.auto_timer.setInterval(value)
            
    def send_button_command(self, command):
        if not self.is_connected:
            QMessageBox.warning(self, "Uyarı", "Önce bağlantı kurun!")
            return
            
        try:
            # Hex string'i byte array'e çevir
            hex_bytes = bytes.fromhex(command.replace(" ", ""))
            self.udp_socket.sendto(hex_bytes, (self.target_ip, self.target_port))
            
            self.log_message(f"📤 Buton komutu gönderildi: {command}")
            self.update_packet_count()
            
        except Exception as e:
            self.log_message(f"❌ Komut gönderme hatası: {str(e)}")
            
    def send_preset_command(self, command_type, number):
        if not self.is_connected:
            QMessageBox.warning(self, "Uyarı", "Önce bağlantı kurun!")
            return
            
        try:
            # command_type: 0=reset, 1=preset, 2=call
            command = f"81 01 04 3F {command_type:02X} {number:02X} FF"
            hex_bytes = bytes.fromhex(command.replace(" ", ""))
            self.udp_socket.sendto(hex_bytes, (self.target_ip, self.target_port))
            
            command_names = {0: "Reset", 1: "Preset", 2: "Call"}
            self.log_message(f"📤 {command_names[command_type]} {number} gönderildi: {command}")
            self.update_packet_count()
            
        except Exception as e:
            self.log_message(f"❌ Preset komutu gönderme hatası: {str(e)}")
            
    def send_joystick_data(self):
        if not self.is_connected:
            return
            
        try:
            # Joystick verisi: 81 01 06 [x] [y] [x_sign] [y_sign]
            # Format: 81 01 06 [x_hex] [y_hex] [x_sign] [y_sign]
            # x_sign: 0 = pozitif, 1 = negatif
            # y_sign: 1 = pozitif, 3 = negatif (alıcıda y_sign != 1 kontrolü var)
            
            # Sign hesapla: 
            # x_sign: 0 = pozitif, 01 = negatif
            # y_sign: 1 = pozitif, 00 = negatif
            x_sign = 1 if self.joystick_x < 0 else 2 if self.joystick_x > 0 else 3
            y_sign = 3 if self.joystick_y == 0 else 1 if self.joystick_y > 0 else 2
            
            # Mutlak değerler (hexadecimal olarak)
            x_abs = abs(self.joystick_x)
            y_abs = abs(self.joystick_y)
            

            command = f"81 01 06 01 {x_abs:02X} {y_abs:02X} {x_sign:02X} {y_sign:02X} FF"
            hex_bytes = bytes.fromhex(command.replace(" ", ""))
            self.udp_socket.sendto(hex_bytes, (self.target_ip, self.target_port))
            
            self.log_message(f"📤 Joystick: X={self.joystick_x}, Y={self.joystick_y} (Raw: {x_abs},{y_abs} signs:{x_sign},{y_sign})")
            self.update_packet_count()
            
        except Exception as e:
            self.log_message(f"❌ Joystick verisi gönderme hatası: {str(e)}")
            
    def send_zoom_data(self):
        if not self.is_connected:
            return
            
        try:
            # Tam olarak istediğiniz zoom mapping:
            zoom_mapping = {
                0: 27, 1: 26, 2: 25, 3: 24, 4: 23, 5: 22, 6: 21, 7: 20,
                8: "00", 9: 30, 10: 31, 11: 32, 12: 33, 13: 34, 14: 35, 15: 36, 16: 37
            }
            
            zoom_byte = zoom_mapping.get(self.zoom_level, 27)
            command = f"81 01 04 07 {zoom_byte} FF"
            hex_bytes = bytes.fromhex(command.replace(" ", ""))
            self.udp_socket.sendto(hex_bytes, (self.target_ip, self.target_port))
            
            self.log_message(f"📤 Zoom: {self.zoom_level} (Byte: {zoom_byte}) -> Alıcıda: {self.zoom_level}")
            self.update_packet_count()
            
        except Exception as e:
            self.log_message(f"❌ Zoom verisi gönderme hatası: {str(e)}")
            
    def send_position_speed(self):
        if not self.is_connected:
            return
            
        try:
            # Position Speed değişikliği için FOCUS++ veya FOCUS-- komutu gönder
            # Mevcut zoom seviyesini koruyarak sadece speed'i güncelle
            current_zoom = self.zoom_level
            
            # Position Speed komutu gönder (bu komut alıcıda tanımlı değil, sadece log için)
            self.log_message(f"📤 Position Speed: {self.position_speed}")
            
        except Exception as e:
            self.log_message(f"❌ Position Speed gönderme hatası: {str(e)}")
            
    def auto_send_data(self):
        if self.auto_send and self.is_connected:
            self.send_joystick_data()
            self.send_zoom_data()
            # Position Speed sürekli gönderilmez, sadece değiştiğinde gönderilir
            
    def update_packet_count(self):
        current_count = int(self.packet_count.text().split(": ")[1]) + 1
        self.packet_count.setText(f"Paket sayısı: {current_count}")
        self.last_sent.setText(f"Son gönderilen: {time.strftime('%H:%M:%S')}")
        
    def log_message(self, message):
        timestamp = time.strftime("%H:%M:%S")
        self.log_text.append(f"[{timestamp}] {message}")
        
    def check_connection(self):
        if self.is_connected and self.udp_socket:
            try:
                # Test paketi gönder
                test_data = b'\x81\x01\x06\x00\x00\x01\x01'
                self.udp_socket.sendto(test_data, (self.target_ip, self.target_port))
            except:
                self.disconnect_from_target()
                
    def closeEvent(self, event):
        if self.udp_socket:
            self.udp_socket.close()
        event.accept()

if __name__ == "__main__":
    app = QApplication(sys.argv)
    app.setStyle('Fusion')  # Modern görünüm
    
    window = JoystickSimulator()
    window.show()
    
    sys.exit(app.exec_())
