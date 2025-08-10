#!/usr/bin/env python3
"""
Task Tracker - A hierarchical project management application.

This application allows you to create tasks and progress bars with complex
dependency relationships and weighted progress tracking.
"""

try:
    from .models import TaskTrackerModel
    from .ui.main_window import MainWindow
    from .ui.task_widgets import TaskWidgets
    from .ui.progress_widgets import ProgressWidgets
    from .ui.dialogs import ArchiveView, SharedDialogs
    from .shared.popup_stack import PopupStackManager
    from .shared.widgets.widgets_container import WidgetsContainer
except ImportError:
    # Handle running from within the package directory
    from models import TaskTrackerModel
    from ui.main_window import MainWindow
    from ui.task_widgets import TaskWidgets
    from ui.progress_widgets import ProgressWidgets
    from ui.dialogs import ArchiveView, SharedDialogs
    from shared.popup_stack import PopupStackManager
    from shared.widgets.widgets_container import WidgetsContainer


class TaskTrackerApp:
    """
    Main application coordinator that brings together all components.
    Updated with consistent function naming and proper initialization order.
    """
    
    def __init__(self, csv_path):
        self.csv_path = csv_path
        
        # Initialize the model
        self.model = TaskTrackerModel(csv_path)
        
        # Initialize the main window  
        self.main_window = MainWindow(self.model)
        self.main_window.app = self  # so pages can reach self.widgets

        # Popup stack
        self.popup_stack = PopupStackManager(self.main_window, self.model)

        # Shared widget editors container (create this early)
        self.widgets = WidgetsContainer(self.main_window, self.model, self.popup_stack)
        self.widgets.register_with_popup_stack()
        
        # Initialize widget controllers
        self.task_widgets = TaskWidgets(self.main_window, self.model, self.widgets)
        self.progress_widgets = ProgressWidgets(self.main_window, self.model, self.widgets)

        # Assign popup stack to page controllers
        self.task_widgets.popup_stack = self.popup_stack
        self.progress_widgets.popup_stack = self.popup_stack

        # Debug
        print(f"[DEBUG] Popup stack assigned to task_widgets: {self.task_widgets.popup_stack is not None}")
        print(f"[DEBUG] Popup stack assigned to progress_widgets: {self.progress_widgets.popup_stack is not None}")
        
        # Dialogs and archive
        self.shared_dialogs = SharedDialogs(self.main_window)
        self.archive_view = ArchiveView(self.main_window, self.model, self.task_widgets, self.progress_widgets)

        # Cross-widget communication
        self.setup_cross_widget_communication()

    
    def setup_navigation(self):
        """Connect the navigation methods to their respective widget controllers."""        
        # Set up navigation handlers - loading screen will handle the initial view
        self.main_window.setup_navigation_handlers(
            self.progress_widgets.show_progress,
            self.task_widgets.show_tasks,
            self.archive_view.show_archive
        )
    
    def setup_cross_widget_communication(self):
        """Handle communication between different widget controllers."""
        # Allow progress widgets to edit task subitems
        self.progress_widgets.edit_task_dialog = self.task_widgets.edit_task_dialog
        
        # Allow progress widgets to access task creation dialog
        self.main_window._task_widgets = self.task_widgets
        self.main_window._progress_widgets = self.progress_widgets
        
        # Ensure popup stack is available to all components that need it
        if hasattr(self.main_window, 'popup_stack'):
            self.main_window.popup_stack = self.popup_stack
    
    def run(self):
        """Start the application."""
        # Setup navigation first, then start the main loop
        self.setup_navigation()
        self.main_window.run()


def create_gui(csv_path):
    """
    Create and run the task tracker GUI.
    
    Args:
        csv_path (str): Path to the CSV file containing task data
    """
    app = TaskTrackerApp(csv_path)
    app.run()


def main():
    """Main entry point for the application."""
    import sys
    
    if len(sys.argv) > 1:
        csv_path = sys.argv[1]
    else:
        csv_path = "task_tracker.csv"
    
    create_gui(csv_path)


if __name__ == "__main__":
    main()