import sys
import os
from PyQt6.QtWidgets import (
    QApplication, QMainWindow, QWidget, QVBoxLayout, QHBoxLayout, QFileDialog,
    QMessageBox, QSplitter, QLabel, QFrame
)
from PyQt6.QtGui import QIcon, QAction, QKeySequence, QShortcut
from PyQt6.QtCore import Qt
from in_code.player import VideoPlayer
from in_code.timeline import Timeline
from in_code.export_dialog import ExportDialog
from in_code.media_panel import MediaPanel

class MainWindow(QMainWindow):
    def __init__(self):
        super().__init__()
        self.setWindowTitle("CutVid - Video Editor")
        self.setWindowIcon(QIcon("assets/icons/app_icon.png"))
        self.setGeometry(100, 100, 1400, 900)
        
        # Create widgets first
        self.create_widgets()
        # Initialize UI
        self.init_ui()
    
    def create_widgets(self):
        """Create all UI widgets"""
        self.player = VideoPlayer()
        self.timeline = Timeline()
        self.media_panel = MediaPanel()
        
        # Connect timeline to player
        self.timeline.set_player(self.player)
        # Connect media panel to timeline
        self.media_panel.set_timeline(self.timeline)
    
    def init_ui(self):
        """Initialize user interface"""
        main_widget = QWidget()
        main_layout = QVBoxLayout()
        main_layout.setContentsMargins(5, 5, 5, 5)
        main_layout.setSpacing(5)
        
        # Top section with media panel and player
        top_splitter = QSplitter(Qt.Orientation.Horizontal)
        top_splitter.setHandleWidth(2)
        
        # Media Panel (left) - reduced header size
        media_widget = self.create_section_widget("Media", self.media_panel)  # Changed title
        top_splitter.addWidget(media_widget)
        
        # Video Player (right) - improved sizing
        player_widget = self.create_section_widget("Player", self.player)  # Changed title
        top_splitter.addWidget(player_widget)
        
        # Set initial sizes (20% for media, 80% for player)
        top_splitter.setSizes([250, 1150])
        
        # Timeline (bottom)
        timeline_widget = self.create_section_widget("Timeline", self.timeline)
        
        # Main vertical splitter
        main_splitter = QSplitter(Qt.Orientation.Vertical)
        main_splitter.setHandleWidth(2)
        main_splitter.addWidget(top_splitter)
        main_splitter.addWidget(timeline_widget)
        
        # Set initial sizes (70% for top, 30% for timeline)
        main_splitter.setSizes([600, 300])
        
        main_layout.addWidget(main_splitter)
        main_widget.setLayout(main_layout)
        self.setCentralWidget(main_widget)
        
        # Create menu
        self.create_menu()
    
    def create_section_widget(self, title, content_widget):
        """Create a section with title and frame - reduced header size"""
        section_widget = QWidget()
        section_layout = QVBoxLayout()
        section_layout.setContentsMargins(0, 0, 0, 0)
        section_layout.setSpacing(0)
        
        # Section title - reduced size
        title_label = QLabel(title)
        title_label.setStyleSheet("""
            QLabel {
                background-color: #2c3e50;
                color: white;
                padding: 3px;  # Reduced padding
                font-weight: bold;
                font-size: 12px;  # Reduced font size
                border-top-left-radius: 5px;
                border-top-right-radius: 5px;
            }
        """)
        
        # Content frame
        content_frame = QFrame()
        content_frame.setFrameStyle(QFrame.Shape.StyledPanel)
        content_frame.setStyleSheet("""
            QFrame {
                background-color: #34495e;
                border: 1px solid #2c3e50;
                border-radius: 5px;
            }
        """)
        content_layout2 = QVBoxLayout()
        content_layout2.setContentsMargins(5, 5, 5, 5)
        content_layout2.addWidget(content_widget)
        content_frame.setLayout(content_layout2)
        
        section_layout.addWidget(title_label)
        section_layout.addWidget(content_frame)
        section_widget.setLayout(section_layout)
        
        return section_widget
    
    def create_menu(self):
        menubar = self.menuBar()
        menubar.setStyleSheet("""
            QMenuBar {
                background-color: #2c3e50;
                color: white;
                border-bottom: 1px solid #34495e;
            }
            QMenuBar::item {
                padding: 5px 10px;
            }
            QMenuBar::item:selected {
                background-color: #3498db;
            }
        """)
        
        file_menu = menubar.addMenu("File")
        export_menu = menubar.addMenu("Export")
        help_menu = menubar.addMenu("Help")
        
        # File menu
        new_action = QAction("New", self)
        new_action.setShortcut("Ctrl+N")
        new_action.triggered.connect(self.new_project)
        file_menu.addAction(new_action)
        
        open_action = QAction("Open", self)
        open_action.setShortcut("Ctrl+O")
        open_action.triggered.connect(self.open_project)
        file_menu.addAction(open_action)
        
        exit_action = QAction("Exit", self)
        exit_action.setShortcut("Ctrl+Q")
        exit_action.triggered.connect(self.close)
        file_menu.addAction(exit_action)
        
        # Export option
        export_action = QAction("Export", self)
        export_action.triggered.connect(self.open_export_dialog)
        export_menu.addAction(export_action)
        
        # Help menu
        about_action = QAction("About", self)
        about_action.triggered.connect(self.show_about)
        help_menu.addAction(about_action)
    
    def new_project(self):
        """Logic to initialize a new project"""
        reply = QMessageBox.question(
            self, 
            "New Project", 
            "Are you sure you want to create a new project? Any unsaved changes will be lost.",
            QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No,
            QMessageBox.StandardButton.No
        )
        
        if reply == QMessageBox.StandardButton.Yes:
            # Clear timeline
            self.timeline.clear_timeline()
            # Clear media panel
            self.media_panel.clear_media()
            # Reset player
            self.player.stop()
            QMessageBox.information(self, "New Project", "New project created successfully!")
    
    def open_project(self):
        """Open an existing project"""
        options = QFileDialog.Option.DontUseNativeDialog
        file_name, _ = QFileDialog.getOpenFileName(
            self, 
            "Open Project", 
            "", 
            "Project Files (*.proj);;All Files (*)", 
            options=options
        )
        if file_name:
            QMessageBox.information(self, "Open Project", f"Opening project: {file_name}")
            # Here you would add code to load the project file
    
    def open_export_dialog(self):
        """Open the export dialog"""
        # Get clips from timeline
        clips = self.timeline.get_current_clips()
        
        if not clips:
            QMessageBox.warning(self, "No Clips", "Please add clips to the timeline before exporting.")
            return
            
        # Create and show export dialog
        export_dialog = ExportDialog(self)
        export_dialog.set_clips(clips)
        export_dialog.exec()
    
    def show_about(self):
        """Show about dialog"""
        QMessageBox.about(
            self, 
            "About CutVid", 
            "CutVid - Video Editor\n\n"
            "A simple video editing application\n"
            "Version 1.0\n\n"
            "Created with PyQt6 and FFmpeg"
        )

if __name__ == '__main__':
    app = QApplication(sys.argv)
    main_win = MainWindow()
    main_win.show()
    sys.exit(app.exec())