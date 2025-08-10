from PyQt6.QtWidgets import (
    QWidget, QVBoxLayout, QGridLayout, QLabel, QPushButton, QFileDialog, QFrame,
    QMessageBox, QHBoxLayout, QMenu, QApplication, QShortcut
)
from PyQt6.QtGui import QIcon, QPixmap, QDrag, QKeySequence
from PyQt6.QtCore import Qt, QMimeData, QSize, QPoint
import os

def get_icon_for_file(file_path):
    """Get appropriate icon for file based on its extension"""
    ext = os.path.splitext(file_path)[1].lower()
    if ext in [".jpg", ".jpeg", ".png", ".bmp"]:
        pixmap = QPixmap(file_path)
        if not pixmap.isNull():
            return QIcon(pixmap.scaled(64, 64, Qt.AspectRatioMode.KeepAspectRatio,
                                      Qt.TransformationMode.SmoothTransformation))
    elif ext in [".mp4", ".avi", ".mov", ".mkv"]:
        return QIcon("assets/icons/video.png")
    elif ext in [".mp3", ".wav", ".flac"]:
        return QIcon("assets/icons/audio.png")
    return QIcon("assets/icons/file.png")

class MediaItemWidget(QWidget):
    def __init__(self, file_path, index, parent=None):
        super().__init__(parent)
        self.file_path = file_path
        self.index = index
        self.setFixedSize(140, 140)
        self.setMouseTracking(True)
        self.selected = False
        self.drag_start_pos = None
        
        # Create add to timeline icon overlay
        self.add_icon = QLabel(self)
        self.add_icon.setPixmap(QIcon("assets/icons/add-button.png").pixmap(32, 32))
        self.add_icon.setFixedSize(32, 32)
        self.add_icon.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.add_icon.setStyleSheet("""
            QLabel {
                background-color: rgba(52, 152, 219, 200);
                border-radius: 16px;
                padding: 5px;
            }
            QLabel:hover {
                background-color: rgba(52, 152, 219, 255);
            }
        """)
        self.add_icon.hide()
        
        # Set style
        self.update_style()
        
        layout = QVBoxLayout()
        layout.setContentsMargins(10, 10, 10, 10)
        layout.setSpacing(5)
        
        icon = get_icon_for_file(file_path)
        icon_label = QLabel()
        icon_label.setPixmap(icon.pixmap(80, 80))
        icon_label.setAlignment(Qt.AlignmentFlag.AlignCenter)
        
        filename = os.path.basename(file_path)
        # Truncate long filenames
        if len(filename) > 20:
            filename = filename[:17] + "..."
        
        name_label = QLabel(filename)
        name_label.setToolTip(os.path.basename(file_path))
        name_label.setWordWrap(True)
        name_label.setAlignment(Qt.AlignmentFlag.AlignCenter)
        name_label.setStyleSheet("""
            QLabel {
                color: white;
                font-size: 12px;
            }
        """)
        
        layout.addWidget(icon_label)
        layout.addWidget(name_label)
        self.setLayout(layout)
    
    def update_style(self):
        """Update widget style based on selection state"""
        if self.selected:
            self.setStyleSheet("""
                QWidget {
                    background-color: #3498db;
                    border: 2px solid #2980b9;
                    border-radius: 8px;
                }
            """)
        else:
            self.setStyleSheet("""
                QWidget {
                    background-color: #2c3e50;
                    border: 2px solid #34495e;
                    border-radius: 8px;
                }
                QWidget:hover {
                    border-color: #3498db;
                }
            """)
    
    def enterEvent(self, event):
        """Show add to timeline icon on hover"""
        self.add_icon.move(self.width() - 40, 10)
        self.add_icon.show()
        super().enterEvent(event)
    
    def leaveEvent(self, event):
        """Hide add to timeline icon when mouse leaves"""
        self.add_icon.hide()
        super().leaveEvent(event)
    
    def mousePressEvent(self, event):
        """Handle mouse press events"""
        if event.button() == Qt.MouseButton.LeftButton:
            # Check if click is on the add icon
            if self.add_icon.isVisible() and self.add_icon.geometry().contains(event.pos()):
                self.send_to_timeline()
                return
                
            self.drag_start_pos = event.pos()
            # Toggle selection
            if event.modifiers() & Qt.KeyboardModifier.ControlModifier:
                # Ctrl+Click for multi-selection
                self.selected = not self.selected
            elif event.modifiers() & Qt.KeyboardModifier.ShiftModifier:
                # Shift+Click for range selection
                if self.parent() and hasattr(self.parent(), 'handle_shift_click'):
                    self.parent().handle_shift_click(self.index)
            else:
                # Normal click - clear previous selections and select current
                if self.parent() and hasattr(self.parent(), 'clear_selection'):
                    self.parent().clear_selection()
                self.selected = not self.selected
                
            self.update_style()
            # Notify parent
            if self.parent() and hasattr(self.parent(), 'item_selected'):
                self.parent().item_selected(self.index)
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
    
    def send_to_timeline(self):
        """Send this media item to timeline"""
        if self.parent() and hasattr(self.parent(), 'send_to_timeline'):
            self.parent().send_to_timeline(self.index)
    
    def show_context_menu(self, pos):
        """Show context menu"""
        menu = QMenu(self)
        menu.setStyleSheet("""
            QMenu {
                background-color: #2c3e50;
                color: white;
                border: 1px solid #34495e;
                border-radius: 4px;
            }
            QMenu::item {
                padding: 5px 20px;
            }
            QMenu::item:selected {
                background-color: #3498db;
            }
        """)
        
        # Add actions
        send_action = menu.addAction("Send to Timeline")
        send_action.triggered.connect(self.send_to_timeline)
        
        delete_action = menu.addAction("Delete")
        delete_action.triggered.connect(self.delete_item)
        
        menu.addSeparator()
        
        select_all_action = menu.addAction("Select All")
        select_all_action.triggered.connect(self.select_all)
        
        deselect_all_action = menu.addAction("Deselect All")
        deselect_all_action.triggered.connect(self.deselect_all)
        
        menu.exec(self.mapToGlobal(pos))
    
    def select_all(self):
        """Select all items"""
        if self.parent() and hasattr(self.parent(), 'select_all'):
            self.parent().select_all()
    
    def deselect_all(self):
        """Deselect all items"""
        if self.parent() and hasattr(self.parent(), 'deselect_all'):
            self.parent().deselect_all()
    
    def delete_item(self):
        """Delete this item"""
        if self.parent() and hasattr(self.parent(), 'delete_item'):
            self.parent().delete_item(self.index)

class MediaPanel(QWidget):
    def __init__(self):
        super().__init__()
        self.setObjectName("MediaPanel")
        self.layout = QVBoxLayout()
        self.layout.setContentsMargins(0, 0, 0, 0)
        self.layout.setSpacing(0)
        
        # Grid frame for files - now with 2 columns
        self.grid_frame = QFrame()
        self.grid_frame.setStyleSheet("""
            QFrame {
                background-color: #34495e;
                border: none;
            }
        """)
        self.grid_layout = QGridLayout()
        self.grid_layout.setContentsMargins(10, 10, 10, 10)
        self.grid_layout.setSpacing(10)
        self.grid_frame.setLayout(self.grid_layout)
        
        # Controls frame - now only with Add Media button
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
        
        self.add_button = QPushButton("Add Media")
        self.add_button.setIcon(QIcon("assets/icons/add.png"))
        self.add_button.setStyleSheet("""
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
        self.add_button.clicked.connect(self.open_file_dialog)
        self.controls_layout.addWidget(self.add_button)
        
        self.controls_layout.addStretch()
        
        self.layout.addWidget(self.controls_frame)
        self.layout.addWidget(self.grid_frame)
        self.setLayout(self.layout)
        
        self.media_files = []
        self.selected_indexes = set()
        self.setContextMenuPolicy(Qt.ContextMenuPolicy.CustomContextMenu)
        self.customContextMenuRequested.connect(self.show_context_menu)
        self.setFocusPolicy(Qt.FocusPolicy.StrongFocus)
        
        self.rows = 0
        self.columns = 2  # Changed to 2 columns as requested
        self.timeline = None
        
        # Add keyboard shortcuts
        self.select_all_shortcut = QShortcut(QKeySequence("Ctrl+A"), self)
        self.select_all_shortcut.activated.connect(self.select_all)
        
        self.delete_shortcut = QShortcut(QKeySequence("Delete"), self)
        self.delete_shortcut.activated.connect(self.delete_selected_media)
    
    def open_file_dialog(self):
        """Open file dialog to select media files"""
        file_filter = "Media Files (*.mp4 *.avi *.mov *.mkv *.mp3 *.wav *.flac *.jpg *.jpeg *.png *.bmp);;All Files (*)"
        files, _ = QFileDialog.getOpenFileNames(self, "Open Media Files", "", file_filter)
        for file_path in files:
            self.add_media(file_path)
    
    def add_media(self, file_path):
        """Add media file to the panel"""
        if file_path not in self.media_files:
            self.media_files.append(file_path)
            self.refresh_grid()
    
    def refresh_grid(self):
        """Refresh the grid layout to display media files"""
        # Clear existing widgets
        for i in reversed(range(self.grid_layout.count())):
            widget = self.grid_layout.itemAt(i).widget()
            if widget:
                widget.deleteLater()
        
        # Add widgets back
        self.rows = 0
        for idx, file_path in enumerate(self.media_files):
            row = idx // self.columns
            col = idx % self.columns
            widget = MediaItemWidget(file_path, idx, self)
            self.grid_layout.addWidget(widget, row, col)
            self.rows = max(self.rows, row + 1)
        
        # Adjust the grid frame size to avoid empty space
        if len(self.media_files) == 0:
            self.grid_frame.setMinimumHeight(100)
        else:
            self.grid_frame.setMinimumHeight(self.rows * 150)
    
    def item_selected(self, index):
        """Handle item selection"""
        if index in self.selected_indexes:
            self.selected_indexes.remove(index)
        else:
            self.selected_indexes.add(index)
    
    def handle_shift_click(self, index):
        """Handle shift+click for range selection"""
        if not self.selected_indexes:
            self.selected_indexes.add(index)
        else:
            min_idx = min(self.selected_indexes)
            max_idx = max(self.selected_indexes)
            if index < min_idx:
                min_idx = index
            elif index > max_idx:
                max_idx = index
            self.selected_indexes = set(range(min_idx, max_idx + 1))
        
        # Update all widgets
        self.update_selection_display()
    
    def clear_selection(self):
        """Clear all selections"""
        self.selected_indexes.clear()
        self.update_selection_display()
    
    def update_selection_display(self):
        """Update the visual selection state of all widgets"""
        for i in range(len(self.media_files)):
            row = i // self.columns
            col = i % self.columns
            widget = self.grid_layout.itemAtPosition(row, col)
            if widget:
                widget.selected = (i in self.selected_indexes)
                widget.update_style()
    
    def select_all(self):
        """Select all items"""
        self.selected_indexes = set(range(len(self.media_files)))
        self.update_selection_display()
    
    def deselect_all(self):
        """Deselect all items"""
        self.selected_indexes.clear()
        self.update_selection_display()
    
    def delete_item(self, index):
        """Delete item at specified index"""
        if index < len(self.media_files):
            del self.media_files[index]
            # Update selected indexes
            new_selected = set()
            for idx in self.selected_indexes:
                if idx < index:
                    new_selected.add(idx)
                elif idx > index:
                    new_selected.add(idx - 1)
            self.selected_indexes = new_selected
            self.refresh_grid()
    
    def delete_selected_media(self):
        """Delete selected media files"""
        if not self.selected_indexes:
            QMessageBox.information(self, "No Selection", "Please select media files to delete.")
            return
            
        reply = QMessageBox.question(
            self, 
            "Confirm Delete", 
            f"Are you sure you want to delete {len(self.selected_indexes)} selected file(s)?",
            QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No,
            QMessageBox.StandardButton.No
        )
        
        if reply == QMessageBox.StandardButton.Yes:
            # Sort indexes in descending order to avoid index shifting when removing
            sorted_indexes = sorted(self.selected_indexes, reverse=True)
            for idx in sorted_indexes:
                del self.media_files[idx]
            self.selected_indexes.clear()
            self.refresh_grid()
    
    def send_to_timeline(self, index=None):
        """Send media file to timeline"""
        if not self.timeline:
            QMessageBox.warning(self, "No Timeline", "No timeline available to add media to.")
            return
            
        if index is not None:
            # Send specific item
            self.timeline.add_clip(self.media_files[index])
        else:
            # Send selected items
            if not self.selected_indexes:
                QMessageBox.information(self, "No Selection", "Please select media files to send to timeline.")
                return
                
            # Sort indexes to maintain order
            sorted_indexes = sorted(self.selected_indexes)
            for idx in sorted_indexes:
                self.timeline.add_clip(self.media_files[idx])
    
    def show_context_menu(self, pos):
        """Show context menu at the specified position"""
        context_menu = QMenu(self)
        context_menu.setStyleSheet("""
            QMenu {
                background-color: #2c3e50;
                color: white;
                border: 1px solid #34495e;
                border-radius: 4px;
            }
            QMenu::item {
                padding: 5px 20px;
            }
            QMenu::item:selected {
                background-color: #3498db;
            }
        """)
        
        # Add actions
        send_action = context_menu.addAction("Send to Timeline")
        send_action.triggered.connect(lambda: self.send_to_timeline())
        
        delete_action = context_menu.addAction("Delete Selected")
        delete_action.triggered.connect(self.delete_selected_media)
        delete_action.setEnabled(len(self.selected_indexes) > 0)
        
        context_menu.addSeparator()
        
        select_all_action = context_menu.addAction("Select All")
        select_all_action.triggered.connect(self.select_all)
        
        deselect_all_action = context_menu.addAction("Deselect All")
        deselect_all_action.triggered.connect(self.deselect_all)
        deselect_all_action.setEnabled(len(self.selected_indexes) > 0)
        
        context_menu.addSeparator()
        
        add_action = context_menu.addAction("Add Media")
        add_action.triggered.connect(self.open_file_dialog)
        
        context_menu.exec(self.mapToGlobal(pos))
    
    def set_timeline(self, timeline):
        """Set the timeline reference"""
        self.timeline = timeline
    
    def clear_media(self):
        """Clear all media files from the panel"""
        self.media_files = []
        self.selected_indexes.clear()
        self.refresh_grid()
    
    def keyPressEvent(self, event):
        """Handle key press events"""
        if event.key() == Qt.Key.Key_Delete:
            self.delete_selected_media()
        else:
            super().keyPressEvent(event)