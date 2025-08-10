from PyQt6.QtWidgets import (
    QDialog, QVBoxLayout, QHBoxLayout, QLabel, QComboBox, QPushButton, QFileDialog,
    QProgressBar, QCheckBox, QMessageBox, QGroupBox, QSlider
)
from PyQt6.QtCore import Qt, QTimer, QThread, pyqtSignal
import os
import subprocess
import tempfile
import shutil

class ExportProcessingThread(QThread):
    progress_updated = pyqtSignal(int)
    finished = pyqtSignal()
    error = pyqtSignal(str)
    
    def __init__(self, clips, output_path, format, framerate, remove_silence=False, silence_threshold=-35):
        super().__init__()
        self.clips = clips
        self.output_path = output_path
        self.format = format
        self.framerate = framerate
        self.remove_silence = remove_silence
        self.silence_threshold = silence_threshold
        self.temp_dir = tempfile.mkdtemp()
    
    def run(self):
        try:
            if len(self.clips) == 0:
                self.error.emit("No clips to export")
                return
            
            # If there's only one clip, process it directly
            if len(self.clips) == 1:
                self.process_single_clip(self.clips[0])
            else:
                # If there are multiple clips, merge them first
                self.process_multiple_clips()
            
            # Clean up temp files
            self.cleanup_temp_files()
            self.finished.emit()
        except Exception as e:
            self.error.emit(str(e))
            self.cleanup_temp_files()
    
    def process_single_clip(self, clip_path):
        """Process a single clip with optimized settings"""
        if self.remove_silence:
            cmd = [
                "ffmpeg",
                "-i", clip_path,
                "-af", f"silenceremove=start_periods=1:start_duration=0.5:start_threshold={self.silence_threshold}dB:stop_periods=-1:stop_duration=0.5:stop_threshold={self.silence_threshold}dB:detection=peak",
                "-c:v", "libx264",
                "-preset", "medium",
                "-crf", "23",
                "-profile:v", "high",
                "-level", "4.1",
                "-pix_fmt", "yuv420p",
                "-movflags", "+faststart",
                "-c:a", "aac",
                "-b:a", "128k",
                "-ar", "44100",
                "-y", self.output_path
            ]
        else:
            # Direct copy without re-encoding
            cmd = [
                "ffmpeg",
                "-i", clip_path,
                "-c", "copy",
                "-y", self.output_path
            ]
        self.run_ffmpeg_command(cmd)
    
    def process_multiple_clips(self):
        """Process multiple clips"""
        temp_files = []
        for i, clip_path in enumerate(self.clips):
            temp_file = os.path.join(self.temp_dir, f"temp_{i}.{self.format}")
            if self.remove_silence:
                cmd = [
                    "ffmpeg",
                    "-i", clip_path,
                    "-af", f"silenceremove=start_periods=1:start_duration=0.5:start_threshold={self.silence_threshold}dB:stop_periods=-1:stop_duration=0.5:stop_threshold={self.silence_threshold}dB:detection=peak",
                    "-c:v", "libx264",
                    "-preset", "medium",
                    "-crf", "23",
                    "-profile:v", "high",
                    "-level", "4.1",
                    "-pix_fmt", "yuv420p",
                    "-c:a", "aac",
                    "-b:a", "128k",
                    "-ar", "44100",
                    "-y", temp_file
                ]
            else:
                cmd = [
                    "ffmpeg",
                    "-i", clip_path,
                    "-c", "copy",
                    "-y", temp_file
                ]
            subprocess.run(cmd, check=True, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
            temp_files.append(temp_file)
        
        list_file = os.path.join(self.temp_dir, "file_list.txt")
        with open(list_file, "w", encoding="utf-8") as f:
            for temp_file in temp_files:
                f.write(f"file '{temp_file}'\n")
        
        cmd = [
            "ffmpeg",
            "-f", "concat",
            "-safe", "0",
            "-i", list_file,
            "-c", "copy",
            "-movflags", "+faststart",
            "-y", self.output_path
        ]
        self.run_ffmpeg_command(cmd)
    
    def run_ffmpeg_command(self, cmd):
        """Run the ffmpeg command"""
        process = subprocess.Popen(cmd, stdout=subprocess.PIPE, stderr=subprocess.PIPE)
        while True:
            output = process.stderr.readline()  # Changed from stdout to stderr for progress info
            if output == b"" and process.poll() is not None:
                break
            if output:
                # Try to parse progress information from ffmpeg output
                output_str = output.decode('utf-8', errors='ignore')
                if "time=" in output_str:
                    try:
                        time_str = output_str.split("time=")[1].split(" ")[0]
                        h, m, s = time_str.split(':')
                        total_seconds = int(h) * 3600 + int(m) * 60 + float(s)
                        # Emit progress (assuming max 100%)
                        progress = min(int(total_seconds * 10), 100)  # Adjust the multiplier as needed
                        self.progress_updated.emit(progress)
                    except:
                        pass
        return_code = process.poll()
        if return_code != 0:
            self.error.emit(f"FFmpeg error: {return_code}")
    
    def cleanup_temp_files(self):
        """Clean up temporary files"""
        shutil.rmtree(self.temp_dir, ignore_errors=True)

class ExportDialog(QDialog):
    def __init__(self, parent=None):
        super().__init__(parent)
        self.setWindowTitle("Export Video")
        self.setModal(True)
        self.setStyleSheet("""
            QDialog {
                background-color: #34495e;
                color: white;
            }
        """)
        self.layout = QVBoxLayout(self)
        
        self.format_label = QLabel("Select export format:")
        self.format_label.setStyleSheet("color: white; font-weight: bold; margin-top: 10px;")
        self.format_combo = QComboBox()
        self.format_combo.addItems(["mp4", "avi", "mov"])
        self.format_combo.setStyleSheet("""
            QComboBox {
                background-color: #2c3e50;
                color: white;
                border: 1px solid #34495e;
                border-radius: 4px;
                padding: 5px;
            }
            QComboBox::drop-down {
                border: none;
            }
            QComboBox::down-arrow {
                image: none;
                border-left: 5px solid transparent;
                border-right: 5px solid transparent;
                border-top: 5px solid white;
            }
        """)
        self.layout.addWidget(self.format_label)
        self.layout.addWidget(self.format_combo)
        
        # إضافة خيارات الإزالة
        self.remove_silence_checkbox = QCheckBox("Remove silence")
        self.remove_silence_checkbox.setStyleSheet("""
            QCheckBox {
                color: white;
                spacing: 8px;
            }
            QCheckBox::indicator {
                width: 16px;
                height: 16px;
                border-radius: 3px;
                background-color: #2c3e50;
                border: 1px solid #34495e;
            }
            QCheckBox::indicator:checked {
                background-color: #3498db;
            }
        """)
        self.layout.addWidget(self.remove_silence_checkbox)
        
        self.output_path_label = QLabel("Output path: ")
        self.output_path_label.setStyleSheet("color: white; font-weight: bold; margin-top: 10px;")
        self.output_path_text = QLabel("Not selected")
        self.output_path_text.setStyleSheet("color: #3498db;")
        output_path_layout = QHBoxLayout()
        output_path_layout.addWidget(self.output_path_label)
        output_path_layout.addWidget(self.output_path_text)
        self.layout.addLayout(output_path_layout)
        
        # زر لاختيار مسار الإخراج
        self.browse_button = QPushButton("Browse")
        self.browse_button.setStyleSheet("""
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
        self.browse_button.clicked.connect(self.select_output_path)
        self.layout.addWidget(self.browse_button)
        
        self.progress_bar = QProgressBar(self)
        self.progress_bar.setStyleSheet("""
            QProgressBar {
                background-color: #2c3e50;
                color: white;
                border: none;
                border-radius: 4px;
                text-align: center;
            }
            QProgressBar::chunk {
                background-color: #3498db;
                border-radius: 4px;
            }
        """)
        self.layout.addWidget(self.progress_bar)
        
        self.export_button = QPushButton("Export")
        self.export_button.setStyleSheet("""
            QPushButton {
                background-color: #27ae60;
                color: white;
                border: none;
                border-radius: 4px;
                padding: 8px 16px;
                font-weight: bold;
                font-size: 14px;
            }
            QPushButton:hover {
                background-color: #229954;
            }
        """)
        self.export_button.clicked.connect(self.export_video)
        self.layout.addWidget(self.export_button)
        
        self.setLayout(self.layout)
        
        # Initialize variables
        self.selected_output_path = ""
        self.clips = []  # Should be set from outside
    
    def select_output_path(self):
        options = QFileDialog.Option.DontUseNativeDialog
        file_name, _ = QFileDialog.getSaveFileName(
            self, 
            "Save File", 
            "", 
            "Video Files (*.mp4 *.avi *.mov);;All Files (*)", 
            options=options
        )
        if file_name:
            self.selected_output_path = file_name
            self.output_path_text.setText(file_name)
    
    def set_clips(self, clips):
        """Set the video clips to be exported"""
        self.clips = clips
    
    def export_video(self):
        if not self.clips:
            QMessageBox.warning(self, "Warning", "No clips to export")
            return
            
        if not self.selected_output_path:
            QMessageBox.warning(self, "Warning", "Please select an output path")
            return
            
        format = self.format_combo.currentText()
        remove_silence = self.remove_silence_checkbox.isChecked()
        
        # Disable UI during export
        self.export_button.setEnabled(False)
        self.browse_button.setEnabled(False)
        self.format_combo.setEnabled(False)
        self.remove_silence_checkbox.setEnabled(False)
        
        # Create and start the export thread
        self.export_thread = ExportProcessingThread(
            self.clips, 
            self.selected_output_path, 
            format, 
            30,  # Default framerate
            remove_silence=remove_silence
        )
        
        self.export_thread.progress_updated.connect(self.progress_bar.setValue)
        self.export_thread.finished.connect(self.export_finished)
        self.export_thread.error.connect(self.export_error)
        
        self.export_thread.start()
    
    def export_finished(self):
        """Called when export is finished"""
        QMessageBox.information(self, "Success", "Video exported successfully")
        # Re-enable UI
        self.export_button.setEnabled(True)
        self.browse_button.setEnabled(True)
        self.format_combo.setEnabled(True)
        self.remove_silence_checkbox.setEnabled(True)
        self.accept()
    
    def export_error(self, error_msg):
        """Called when export encounters an error"""
        QMessageBox.critical(self, "Error", f"Export failed: {error_msg}")
        # Re-enable UI
        self.export_button.setEnabled(True)
        self.browse_button.setEnabled(True)
        self.format_combo.setEnabled(True)
        self.remove_silence_checkbox.setEnabled(True)