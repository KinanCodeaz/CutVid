from PyQt6.QtWidgets import (
    QWidget, QVBoxLayout, QHBoxLayout, QLabel, QPushButton, QSlider, QFrame, QStyle
)
from PyQt6.QtCore import Qt, QTimer, pyqtSignal, QUrl, QEvent
from PyQt6.QtGui import QPixmap, QIcon
from PyQt6.QtMultimedia import QMediaPlayer, QAudioOutput
from PyQt6.QtMultimediaWidgets import QVideoWidget
from PyQt6.QtCore import QTime
import os

class VideoPlayer(QWidget):
    position_changed = pyqtSignal(int)  # Signal for timeline playhead
    
    def __init__(self):
        super().__init__()
        self.layout = QVBoxLayout()
        self.layout.setContentsMargins(0, 0, 0, 0)
        self.layout.setSpacing(0)
        
        # Video display widget - improved sizing
        self.video_widget = QVideoWidget()
        self.video_widget.setMinimumSize(640, 360)  # Set minimum size
        self.video_widget.setStyleSheet("""
            QVideoWidget {
                background-color: #000000;
                border: 2px solid #2c3e50;
                border-radius: 5px;
            }
        """)
        
        # Media player
        self.media_player = QMediaPlayer()
        self.audio_output = QAudioOutput()
        self.media_player.setAudioOutput(self.audio_output)
        self.media_player.setVideoOutput(self.video_widget)
        
        # Time display
        self.time_display = QLabel("00:00:00 / 00:00:00")
        self.time_display.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.time_display.setStyleSheet("""
            QLabel {
                color: #ecf0f1;
                font-size: 14px;
                font-weight: bold;
                padding: 5px;
                background-color: #2c3e50;
                border-radius: 4px;
            }
        """)
        
        # Controls frame
        self.controls_frame = QFrame()
        self.controls_frame.setStyleSheet("""
            QFrame {
                background-color: #2c3e50;
                border: none;
            }
        """)
        self.controls_layout = QHBoxLayout()
        self.controls_layout.setContentsMargins(10, 10, 10, 10)
        self.controls_frame.setLayout(self.controls_layout)
        
        # Control buttons
        self.play_button = self.create_button("Play", "assets/icons/play.png")
        self.play_button.clicked.connect(self.toggle_play)
        self.controls_layout.addWidget(self.play_button)
        
        self.stop_button = self.create_button("Stop", "assets/icons/stop.png")
        self.stop_button.clicked.connect(self.stop)
        self.controls_layout.addWidget(self.stop_button)
        
        self.progress_slider = QSlider(Qt.Orientation.Horizontal)
        self.progress_slider.setRange(0, 0)
        self.progress_slider.setValue(0)
        self.progress_slider.setStyleSheet("""
            QSlider::groove:horizontal {
                background: #34495e;
                height: 8px;
                border-radius: 4px;
            }
            QSlider::handle:horizontal {
                background: #3498db;
                width: 16px;
                height: 16px;
                border-radius: 8px;
                margin: -4px 0;
            }
        """)
        self.progress_slider.sliderPressed.connect(self.on_slider_pressed)
        self.progress_slider.sliderReleased.connect(self.on_slider_released)
        self.controls_layout.addWidget(self.progress_slider)
        
        self.volume_slider = QSlider(Qt.Orientation.Horizontal)
        self.volume_slider.setRange(0, 100)
        self.volume_slider.setValue(70)
        self.volume_slider.setFixedWidth(100)
        self.volume_slider.setStyleSheet("""
            QSlider::groove:horizontal {
                background: #34495e;
                height: 8px;
                border-radius: 4px;
            }
            QSlider::handle:horizontal {
                background: #3498db;
                width: 16px;
                height: 16px;
                border-radius: 8px;
                margin: -4px 0;
            }
        """)
        self.volume_slider.valueChanged.connect(self.set_volume)
        self.controls_layout.addWidget(self.volume_slider)
        
        self.fullscreen_button = self.create_button("Fullscreen", "assets/icons/fullscreen.png")
        self.fullscreen_button.clicked.connect(self.toggle_fullscreen)
        self.controls_layout.addWidget(self.fullscreen_button)
        
        self.layout.addWidget(self.video_widget, 1)  # Give video widget more space
        self.layout.addWidget(self.time_display)
        self.layout.addWidget(self.controls_frame)
        self.setLayout(self.layout)
        
        # Player state
        self.current_file = None
        self.is_playing = False
        self.slider_pressed = False
        self.is_fullscreen = False
        
        # Connect media player signals
        self.media_player.positionChanged.connect(self.on_position_changed)
        self.media_player.durationChanged.connect(self.on_duration_changed)
        
        # Timer for updating playback
        self.timer = QTimer()
        self.timer.timeout.connect(self.update_position)
        self.timer.setInterval(100)  # Update every 100ms
    
    def create_button(self, text, icon_path):
        """Create a button with icon and text"""
        button = QPushButton(text)
        if os.path.exists(icon_path):
            button.setIcon(QIcon(icon_path))
        button.setStyleSheet("""
            QPushButton {
                background-color: #3498db;
                color: white;
                border: none;
                border-radius: 4px;
                padding: 6px 12px;
                font-weight: bold;
            }
            QPushButton:hover {
                background-color: #2980b9;
            }
        """)
        return button
    
    def load_media(self, file_path):
        """Load the media file without auto-playing"""
        self.current_file = file_path
        self.media_player.setSource(QUrl.fromLocalFile(file_path))
        # Don't auto-play
        self.timer.start()
    
    def toggle_play(self):
        """Toggle play and pause"""
        if self.media_player.playbackState() == QMediaPlayer.PlaybackState.PlayingState:
            self.media_player.pause()
            self.is_playing = False
            self.play_button.setText("Play")
        else:
            self.media_player.play()
            self.is_playing = True
            self.play_button.setText("Pause")
    
    def stop(self):
        """Stop the media player"""
        self.media_player.stop()
        self.is_playing = False
        self.play_button.setText("Play")
        self.progress_slider.setValue(0)
    
    def update_position(self):
        """Update the position slider and time display"""
        if not self.slider_pressed:
            position = self.media_player.position()
            self.progress_slider.setValue(position)
            self.update_time_display(position)
    
    def on_position_changed(self, position):
        """Handle position change from media player"""
        if not self.slider_pressed:
            self.progress_slider.setValue(position)
            self.update_time_display(position)
        # Emit signal for timeline
        self.position_changed.emit(position // 1000)  # Convert to seconds
    
    def update_time_display(self, position):
        """Update the time display"""
        current_time = QTime(0, 0).addMSecs(position).toString("hh:mm:ss")
        duration = self.media_player.duration()
        if duration > 0:
            total_time = QTime(0, 0).addMSecs(duration).toString("hh:mm:ss")
            self.time_display.setText(f"{current_time} / {total_time}")
        else:
            self.time_display.setText(f"{current_time} / 00:00:00")
    
    def on_duration_changed(self, duration):
        """Set the progress slider max value"""
        self.progress_slider.setRange(0, duration)
        self.update_time_display(0)
    
    def on_slider_pressed(self):
        """Handle slider pressed event"""
        self.slider_pressed = True
    
    def on_slider_released(self):
        """Seek to the new position when slider is released"""
        if self.slider_pressed:
            self.media_player.setPosition(self.progress_slider.value())
            self.slider_pressed = False
    
    def set_volume(self, value):
        """Set the volume of the player"""
        self.audio_output.setVolume(value / 100.0)
    
    def toggle_fullscreen(self):
        """Toggle fullscreen mode"""
        if self.is_fullscreen:
            self.showNormal()
            self.is_fullscreen = False
        else:
            self.showFullScreen()
            self.is_fullscreen = True
    
    def event(self, event):
        """Override event handler to catch key press events"""
        if event.type() == QEvent.Type.KeyPress:
            key_event = event
            if key_event.key() == Qt.Key.Key_Space:
                # Handle space key for play/pause
                self.toggle_play()
                return True  # Event was handled
        return super().event(event)