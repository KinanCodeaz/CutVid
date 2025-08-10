from PyQt6.QtWidgets import (
    QWidget, QVBoxLayout, QHBoxLayout, QLabel, QPushButton, QCheckBox, QProgressBar, 
    QScrollArea, QMessageBox, QSlider, QFrame, QApplication, QGraphicsScene, QGraphicsView
)
from PyQt6.QtCore import Qt, QTimer, QThread, pyqtSignal, QRectF, QPointF, QEvent, QMimeData, QSize  # نقل QSize هنا
from PyQt6.QtGui import QPixmap, QPainter, QColor, QPen, QWheelEvent, QKeySequence, QShortcut, QDrag, QPainterPath
import os
import wave
import struct
import subprocess
import tempfile
import librosa
import numpy as np
import shutil

class WaveformWidget(QWidget):
    def __init__(self, file_path, parent=None):
        super().__init__(parent)
        self.file_path = file_path
        self.temp_wav = None
        self.silent_regions = []
        self.setMinimumHeight(60)
        self.setMaximumHeight(60)
        self.setMouseTracking(True)
        
        # Load data
        self.load_wave_data()
        
    def load_wave_data(self):
        """Load waveform data"""
        if not self.file_path.lower().endswith(".wav"):
            self.temp_wav = extract_audio_to_wav(self.file_path)
            if self.temp_wav:
                self.file_path = self.temp_wav
            
        self.samples = self.get_wave_samples(self.file_path)
        self.silent_regions = self.detect_silent_regions()
        
    def detect_silent_regions(self):
        """Detect silent regions"""
        try:
            y, sr = librosa.load(self.file_path, sr=None)
            non_silent_intervals = librosa.effects.split(
                y, 
                top_db=20,
                frame_length=2048,
                hop_length=512
            )
            
            silent_regions = []
            prev_end = 0
            
            for start, end in non_silent_intervals:
                start_sec = start / sr
                end_sec = end / sr
                
                if start_sec > prev_end:
                    silent_regions.append((prev_end, start_sec))
                prev_end = end_sec
            
            if prev_end < len(y) / sr:
                silent_regions.append((prev_end, len(y) / sr))
                
            return silent_regions
        except Exception as e:
            print(f"Error detecting silence: {e}")
            return []
    
    def get_wave_samples(self, file_path):
        """Get waveform samples"""
        if not file_path or not os.path.exists(file_path):
            return []
        try:
            with wave.open(file_path, "rb") as wf:
                n_frames = wf.getnframes()
                frames = wf.readframes(n_frames)
                if wf.getsampwidth() == 2:
                    fmt = "<" + str(n_frames) + "h"
                    samples = struct.unpack(fmt, frames)
                    step = max(1, len(samples) // 200)
                    return samples[::step]
        except Exception as e:
            print("Waveform error:", e)
        return []
    
    def get_duration(self):
        """Get clip duration"""
        try:
            with wave.open(self.file_path, "rb") as wf:
                return wf.getnframes() / wf.getframerate()
        except:
            return 0
    
    def paintEvent(self, event):
        """Draw waveform with silent regions highlighted"""
        painter = QPainter(self)
        w = self.width()
        h = self.height()
        mid = h // 2
        
        # Draw waveform
        if len(self.samples) > 0:
            max_amp = max(max(self.samples), abs(min(self.samples)))
            if max_amp == 0:
                max_amp = 1
                
            n = len(self.samples)
            pen = QPen(QColor("#2ecc71"), 1)
            painter.setPen(pen)
            
            for i, sample in enumerate(self.samples):
                x = int(i * w / n)
                y = int((sample / max_amp) * (h // 2))
                painter.drawLine(x, mid, x, mid - y)
        
        # Highlight silent regions
        painter.setBrush(QColor(255, 0, 0, 100))
        painter.setPen(Qt.PenStyle.NoPen)
        
        for start, end in self.silent_regions:
            start_x = int((start / self.get_duration()) * w)
            end_x = int((end / self.get_duration()) * w)
            painter.drawRect(start_x, 0, end_x - start_x, h)
    
    def closeEvent(self, event):
        # Clean up temp file
        if self.temp_wav and os.path.exists(self.temp_wav):
            os.remove(self.temp_wav)
        super().closeEvent(event)

class TimelineClip(QWidget):
    def __init__(self, file_path, file_type, start_time=0):
        super().__init__()
        self.file_path = file_path
        self.file_type = file_type
        self.start_time = start_time  # Start time in timeline
        self.setFixedHeight(110)
        self.setMouseTracking(True)
        self.selected = False
        self.drag_start_pos = None
        
        self.setStyleSheet("""
            QWidget {
                background-color: #2c3e50;
                border: 2px solid #34495e;
                border-radius: 8px;
            }
            QWidget:hover {
                border-color: #3498db;
            }
            QWidget[selected="true"] {
                background-color: #3498db;
                border: 2px solid #2980b9;
            }
        """)
        
        layout = QVBoxLayout()
        layout.setSpacing(2)
        layout.setContentsMargins(4, 4, 4, 4)
        
        if file_type == "video":
            video_row = QHBoxLayout()
            thumb = extract_video_thumbnail(file_path)
            thumb_label = QLabel()
            thumb_label.setPixmap(thumb)
            thumb_label.setFixedSize(80, 60)
            video_name = QLabel(f"🎬 {os.path.basename(file_path)}")
            video_name.setStyleSheet("color: white; font-weight: bold;")
            video_row.addWidget(thumb_label)
            video_row.addWidget(video_name)
            layout.addLayout(video_row)
            audio_wave = WaveformWidget(file_path)
            layout.addWidget(audio_wave)
        elif file_type == "audio":
            audio_name = QLabel(f"🔊 {os.path.basename(file_path)}")
            audio_name.setStyleSheet("color: white; font-weight: bold;")
            layout.addWidget(audio_name)
            audio_wave = WaveformWidget(file_path)
            layout.addWidget(audio_wave)
        elif file_type == "image":
            img_label = QLabel(f"🖼️ {os.path.basename(file_path)}")
            img_label.setStyleSheet("color: white; font-weight: bold;")
            layout.addWidget(img_label)
            
        self.setLayout(layout)
    
    def mousePressEvent(self, event):
        """Handle mouse press events"""
        if event.button() == Qt.MouseButton.LeftButton:
            self.drag_start_pos = event.pos()
            # Toggle selection
            self.selected = not self.selected
            self.update_style()
            # Notify parent
            if self.parent() and hasattr(self.parent(), 'clip_selected'):
                self.parent().clip_selected(self)
        elif event.button() == Qt.MouseButton.RightButton:
            # Show context menu
            self.show_context_menu(event.pos())
    
    def mouseMoveEvent(self, event):
        """Handle mouse move events for dragging"""
        if self.drag_start_pos is not None and (event.pos() - self.drag_start_pos).manhattanLength() > QApplication.startDragDistance():
            # Start drag
            drag = QDrag(self)
            mime_data = QMimeData()
            mime_data.setText(self.file_path)
            drag.setMimeData(mime_data)
            
            # Create a pixmap for the drag
            pixmap = QPixmap(self.size())
            pixmap.fill(Qt.GlobalColor.transparent)
            painter = QPainter(pixmap)
            painter.setOpacity(0.7)
            self.render(pixmap)
            painter.end()
            
            drag.setPixmap(pixmap)
            drag.setHotSpot(event.pos())
            
            # Execute drag
            drag.exec()
    
    def mouseReleaseEvent(self, event):
        """Handle mouse release events"""
        self.drag_start_pos = None
    
    def update_style(self):
        """Update widget style based on selection state"""
        self.setProperty("selected", self.selected)
        self.style().unpolish(self)
        self.style().polish(self)
    
    def show_context_menu(self, pos):
        """Show context menu"""
        menu = QMenu(self)
        delete_action = menu.addAction("Delete")
        delete_action.triggered.connect(self.delete_clip)
        menu.exec(self.mapToGlobal(pos))
    
    def delete_clip(self):
        """Delete this clip"""
        if self.parent() and hasattr(self.parent(), 'remove_clip'):
            self.parent().remove_clip(self)

class TimelineTrack(QWidget):
    def __init__(self, track_name, parent=None):
        super().__init__(parent)
        self.track_name = track_name
        self.layout = QHBoxLayout(self)
        self.layout.setContentsMargins(0, 0, 0, 0)
        self.layout.setSpacing(2)
        self.clips = []
        self.setAcceptDrops(True)
        self.setMinimumHeight(120)
        
        # Track label
        self.label = QLabel(track_name)
        self.label.setFixedWidth(100)
        self.label.setStyleSheet("""
            QLabel {
                background-color: #1a252f;
                color: white;
                padding: 5px;
                font-weight: bold;
                border-right: 1px solid #34495e;
            }
        """)
        self.layout.addWidget(self.label)
        
        # Clips container
        self.clips_container = QWidget()
        self.clips_layout = QHBoxLayout(self.clips_container)
        self.clips_layout.setContentsMargins(5, 5, 5, 5)
        self.clips_layout.setSpacing(5)
        self.clips_container.setStyleSheet("""
            QWidget {
                background-color: #2c3e50;
                border-radius: 5px;
            }
        """)
        self.layout.addWidget(self.clips_container)
    
    def add_clip(self, file_path):
        """Add a clip to this track"""
        clip = TimelineClip(file_path, get_file_type(file_path))
        self.clips_layout.addWidget(clip)
        self.clips.append(clip)
        return clip
    
    def remove_clip(self, clip):
        """Remove a clip from this track"""
        if clip in self.clips:
            self.clips.remove(clip)
            self.clips_layout.removeWidget(clip)
            clip.deleteLater()
    
    def clip_selected(self, clip):
        """Handle clip selection"""
        # Deselect other clips
        for c in self.clips:
            if c != clip:
                c.selected = False
                c.update_style()
        
        # Notify parent timeline
        if self.parent() and hasattr(self.parent(), 'clip_selected'):
            self.parent().clip_selected(clip)
    
    def dragEnterEvent(self, event):
        """Handle drag enter events"""
        if event.mimeData().hasText():
            event.acceptProposedAction()
    
    def dropEvent(self, event):
        """Handle drop events"""
        file_path = event.mimeData().text()
        if file_path:
            self.add_clip(file_path)

class Timeline(QWidget):
    def __init__(self):
        super().__init__()
        self.setStyleSheet("""
            QWidget {
                background-color: #34495e;
                border: 1px solid #2c3e50;
                border-radius: 5px;
            }
        """)
        self.layout = QVBoxLayout(self)
        self.setLayout(self.layout)
        self.setAcceptDrops(True)
        self.tracks = []
        self.zoom_level = 1.0
        self.player = None  # Will be set later
        self.current_position = 0  # Current playback position in seconds
        self.selected_clip = None
        
        # Edit controls
        self.edit_controls = QHBoxLayout()
        
        # Zoom controls
        self.zoom_in_btn = QPushButton("+")
        self.zoom_in_btn.setFixedSize(30, 30)
        self.zoom_in_btn.setStyleSheet("""
            QPushButton {
                background-color: #3498db;
                color: white;
                border: none;
                border-radius: 4px;
                font-weight: bold;
            }
            QPushButton:hover {
                background-color: #2980b9;
            }
        """)
        self.zoom_in_btn.clicked.connect(self.zoom_in)
        self.edit_controls.addWidget(self.zoom_in_btn)
        
        self.zoom_out_btn = QPushButton("-")
        self.zoom_out_btn.setFixedSize(30, 30)
        self.zoom_out_btn.setStyleSheet("""
            QPushButton {
                background-color: #3498db;
                color: white;
                border: none;
                border-radius: 4px;
                font-weight: bold;
            }
            QPushButton:hover {
                background-color: #2980b9;
            }
        """)
        self.zoom_out_btn.clicked.connect(self.zoom_out)
        self.edit_controls.addWidget(self.zoom_out_btn)
        
        self.layout.addLayout(self.edit_controls)
        
        # Timeline ruler with playhead
        self.ruler_widget = QWidget()
        self.ruler_widget.setFixedHeight(40)
        self.ruler_widget.setStyleSheet("""
            QWidget {
                background-color: #2c3e50;
                border: none;
            }
        """)
        self.ruler_layout = QHBoxLayout(self.ruler_widget)
        self.ruler_layout.setContentsMargins(0, 0, 0, 0)
        self.layout.addWidget(self.ruler_widget)
        
        # Tracks area with scroll
        self.scroll_area = QScrollArea()
        self.scroll_area.setWidgetResizable(True)
        self.scroll_area.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOn)
        self.scroll_area.setVerticalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOn)
        self.scroll_area.setStyleSheet("""
            QScrollArea {
                background-color: #34495e;
                border: none;
            }
            QScrollBar:horizontal {
                background: #2c3e50;
                height: 12px;
                border-radius: 6px;
            }
            QScrollBar::handle:horizontal {
                background: #3498db;
                border-radius: 6px;
                min-width: 20px;
            }
            QScrollBar::add-line:horizontal, QScrollBar::sub-line:horizontal {
                background: none;
            }
            QScrollBar:vertical {
                background: #2c3e50;
                width: 12px;
                border-radius: 6px;
            }
            QScrollBar::handle:vertical {
                background: #3498db;
                border-radius: 6px;
                min-height: 20px;
            }
            QScrollBar::add-line:vertical, QScrollBar::sub-line:vertical {
                background: none;
            }
        """)
        
        # Tracks container
        self.tracks_container = QWidget()
        self.tracks_container.setStyleSheet("""
            QWidget {
                background-color: #34495e;
                border: none;
            }
        """)
        self.tracks_layout = QVBoxLayout(self.tracks_container)
        self.tracks_layout.setContentsMargins(10, 10, 10, 10)
        self.tracks_layout.setSpacing(5)
        
        self.scroll_area.setWidget(self.tracks_container)
        self.layout.addWidget(self.scroll_area)
        
        # Enable zoom with mouse wheel
        self.scroll_area.wheelEvent = self.wheelEvent
        
        # Timer for playhead updates
        self.playhead_timer = QTimer()
        self.playhead_timer.timeout.connect(self.update_playhead)
        self.playhead_timer.setInterval(100)
        
        # Keyboard shortcut for split - changed to 'C'
        self.split_shortcut = QShortcut(QKeySequence("C"), self)
        self.split_shortcut.activated.connect(self.split_clip)
        
        # Add default tracks
        self.add_track("Video 1")
        self.add_track("Audio 1")
        self.add_track("Audio 2")
        
    def set_player(self, player):
        """Set the video player widget"""
        self.player = player
        if player:
            player.position_changed.connect(self.set_playhead_position)
    
    def add_track(self, name=""):
        """Add a new track to the timeline"""
        if not name:
            name = f"Track {len(self.tracks) + 1}"
        
        track = TimelineTrack(name)
        self.tracks_layout.addWidget(track)
        self.tracks.append(track)
        return track
    
    def add_clip(self, file_path, track_index=None):
        """Add clip to timeline at specified track"""
        file_type = get_file_type(file_path)
        
        # Determine which track to add to
        if track_index is None:
            # Auto-select track based on file type
            if file_type == "video":
                track_index = 0  # First video track
            elif file_type == "audio":
                # Find first available audio track
                for i, track in enumerate(self.tracks):
                    if "Audio" in track.track_name:
                        track_index = i
                        break
                if track_index is None:
                    track_index = len(self.tracks)  # Add to new track
            else:
                track_index = len(self.tracks)  # Add to new track
        
        # Create new track if needed
        if track_index >= len(self.tracks):
            if file_type == "video":
                self.add_track(f"Video {len([t for t in self.tracks if 'Video' in t.track_name]) + 1}")
            else:
                self.add_track(f"Audio {len([t for t in self.tracks if 'Audio' in t.track_name]) + 1}")
            track_index = len(self.tracks) - 1
        
        # Add clip to track
        track = self.tracks[track_index]
        clip = track.add_clip(file_path)
        
        # Load in player if it's the first clip
        if len(self.get_all_clips()) == 1 and self.player:
            self.player.load_media(file_path)
        
        return clip
    
    def get_all_clips(self):
        """Get all clips from all tracks"""
        clips = []
        for track in self.tracks:
            clips.extend(track.clips)
        return clips
    
    def clear_timeline(self):
        """Clear all clips from timeline"""
        for track in self.tracks:
            for clip in track.clips[:]:
                track.remove_clip(clip)
    
    def dragEnterEvent(self, event):
        """Handle drag enter events"""
        if event.mimeData().hasText():
            event.acceptProposedAction()
    
    def dropEvent(self, event):
        """Handle drop events"""
        file_path = event.mimeData().text()
        if file_path:
            self.add_clip(file_path)
    
    def clip_selected(self, clip):
        """Handle clip selection"""
        self.selected_clip = clip
        
        # Deselect clips in other tracks
        for track in self.tracks:
            if clip not in track.clips:
                for c in track.clips:
                    c.selected = False
                    c.update_style()
    
    def update_ruler(self):
        """Update timeline ruler"""
        # Clear old items
        for i in reversed(range(self.ruler_layout.count())):
            widget = self.ruler_layout.itemAt(i).widget()
            if widget:
                widget.deleteLater()
        
        # Calculate total duration
        total_duration = 0
        for track in self.tracks:
            for clip in track.clips:
                total_duration += self.get_clip_duration(clip)
        
        if total_duration > 0:
            # Add time markers every 5 seconds
            for t in range(0, int(total_duration) + 1, 5):
                label = QLabel(f"{t}s")
                label.setFixedWidth(50)
                label.setStyleSheet("color: white; padding: 2px;")
                self.ruler_layout.addWidget(label)
        
        # Add playhead
        self.playhead = QFrame()
        self.playhead.setFrameStyle(QFrame.Shape.VLine)
        self.playhead.setLineWidth(2)
        self.playhead.setStyleSheet("background-color: #e74c3c;")
        self.playhead.setFixedHeight(30)
        self.ruler_layout.addWidget(self.playhead)
        
        # Start playhead timer
        self.playhead_timer.start()
        
    def update_playhead(self):
        """Update playhead position"""
        if hasattr(self, 'playhead') and self.playhead:
            # Calculate position based on current playback time
            total_width = self.tracks_container.width()
            total_duration = sum(self.get_clip_duration(clip) for track in self.tracks for clip in track.clips)
            
            if total_duration > 0:
                position_ratio = self.current_position / total_duration
                playhead_x = int(position_ratio * total_width)
                
                # Move playhead (this is a simplified approach)
                # In a real app, you'd need a more sophisticated approach
                self.playhead.move(playhead_x, 0)
    
    def set_playhead_position(self, position):
        """Set playhead position from player"""
        self.current_position = position
    
    def get_clip_duration(self, clip):
        """Get clip duration"""
        if clip is None:
            return 0
            
        try:
            if clip.file_type == "video":
                import cv2
                cap = cv2.VideoCapture(clip.file_path)
                fps = cap.get(cv2.CAP_PROP_FPS)
                frame_count = int(cap.get(cv2.CAP_PROP_FRAME_COUNT))
                duration = frame_count / fps
                cap.release()
                return duration
            elif clip.file_type == "audio":
                with wave.open(clip.file_path, "rb") as wf:
                    return wf.getnframes() / wf.getframerate()
        except:
            pass
        return 0
    
    def wheelEvent(self, event: QWheelEvent):
        """Handle mouse wheel for zoom"""
        pos = event.position()
        scroll_pos = self.scroll_area.horizontalScrollBar().value()
        
        if event.angleDelta().y() > 0:
            self.zoom_level = min(self.zoom_level * 1.1, 3.0)
        else:
            self.zoom_level = max(self.zoom_level / 1.1, 0.5)
        
        self.apply_zoom()
        
        new_scroll_pos = int(scroll_pos * self.zoom_level)
        self.scroll_area.horizontalScrollBar().setValue(new_scroll_pos)
    
    def zoom_in(self):
        """Zoom in timeline"""
        self.zoom_level = min(self.zoom_level * 1.2, 3.0)
        self.apply_zoom()
    
    def zoom_out(self):
        """Zoom out timeline"""
        self.zoom_level = max(self.zoom_level / 1.2, 0.5)
        self.apply_zoom()
    
    def apply_zoom(self):
        """Apply zoom level to all clips"""
        for track in self.tracks:
            for clip in track.clips:
                try:
                    clip.setFixedWidth(int(200 * self.zoom_level))
                except RuntimeError:
                    pass
        
        self.update_ruler()
    
    def split_clip(self):
        """Split clip at current playhead position"""
        if not self.selected_clip:
            QMessageBox.information(self, "No Selection", "Please select a clip to split.")
            return
            
        # Calculate split position within the clip
        split_position = self.current_position
        
        # Ask user for confirmation
        reply = QMessageBox.question(
            self, 
            "Split Clip", 
            f"Are you sure you want to split '{os.path.basename(self.selected_clip.file_path)}' at {split_position:.2f} seconds?",
            QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No,
            QMessageBox.StandardButton.No
        )
        
        if reply == QMessageBox.StandardButton.No:
            return
            
        # Create temporary files for the split parts
        temp_dir = tempfile.mkdtemp()
        base_name = os.path.splitext(os.path.basename(self.selected_clip.file_path))[0]
        ext = os.path.splitext(self.selected_clip.file_path)[1]
        
        part1_path = os.path.join(temp_dir, f"{base_name}_part1{ext}")
        part2_path = os.path.join(temp_dir, f"{base_name}_part2{ext}")
        
        try:
            # Split the clip using ffmpeg
            if self.selected_clip.file_type == "video":
                # Split video
                cmd1 = [
                    "ffmpeg", "-y", "-i", self.selected_clip.file_path,
                    "-t", str(split_position),
                    "-c", "copy", part1_path
                ]
                
                cmd2 = [
                    "ffmpeg", "-y", "-i", self.selected_clip.file_path,
                    "-ss", str(split_position),
                    "-c", "copy", part2_path
                ]
                
                subprocess.run(cmd1, check=True, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
                subprocess.run(cmd2, check=True, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
                
            elif self.selected_clip.file_type == "audio":
                # Split audio
                cmd1 = [
                    "ffmpeg", "-y", "-i", self.selected_clip.file_path,
                    "-t", str(split_position),
                    "-c", "copy", part1_path
                ]
                
                cmd2 = [
                    "ffmpeg", "-y", "-i", self.selected_clip.file_path,
                    "-ss", str(split_position),
                    "-c", "copy", part2_path
                ]
                
                subprocess.run(cmd1, check=True, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
                subprocess.run(cmd2, check=True, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
                
            # Find which track contains the clip
            for track in self.tracks:
                if self.selected_clip in track.clips:
                    # Remove the original clip
                    track.remove_clip(self.selected_clip)
                    
                    # Add the new parts
                    self.add_clip(part1_path, self.tracks.index(track))
                    self.add_clip(part2_path, self.tracks.index(track))
                    break
            
            QMessageBox.information(self, "Success", "Clip split successfully!")
            
        except Exception as e:
            QMessageBox.critical(self, "Error", f"Failed to split clip: {str(e)}")
            
        # Clean up temp directory
        try:
            shutil.rmtree(temp_dir)
        except:
            pass
    
    def get_current_clips(self):
        """Get current clips list"""
        current_clips = []
        for track in self.tracks:
            for clip in track.clips:
                current_clips.append(clip.file_path)
        return current_clips

# Helper functions
def get_file_type(file_path):
    ext = os.path.splitext(file_path)[1].lower()
    if ext in [".mp4", ".avi", ".mov", ".mkv"]:
        return "video"
    elif ext in [".mp3", ".wav", ".flac"]:
        return "audio"
    elif ext in [".jpg", ".jpeg", ".png", ".bmp"]:
        return "image"
    return "unknown"

def extract_video_thumbnail(file_path):
    try:
        from moviepy.editor import VideoFileClip
        clip = VideoFileClip(file_path)
        frame = clip.get_frame(0)
        from PIL import Image
        import io
        img = Image.fromarray(frame)
        buf = io.BytesIO()
        img.save(buf, format='PNG')
        pixmap = QPixmap()
        pixmap.loadFromData(buf.getvalue())
        clip.close()
        return pixmap.scaled(80, 60, Qt.AspectRatioMode.KeepAspectRatio, Qt.TransformationMode.SmoothTransformation)
    except Exception as e:
        print("Thumbnail error:", e)
        return QPixmap(80, 60)

def extract_audio_to_wav(input_file):
    temp_wav = tempfile.mktemp(suffix=".wav")
    command = [
        "ffmpeg", "-y", "-i", input_file,
        "-vn",
        "-acodec", "pcm_s16le", "-ar", "44100", "-ac", "1", temp_wav
    ]
    try:
        subprocess.run(command, check=True, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        return temp_wav
    except Exception as e:
        print("ffmpeg error:", e)
        return None