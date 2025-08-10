try:
    from .. import ThemedComponents
    from .task_editor import TaskEditor
    from .progress_editor import ProgressEditor
except ImportError:
    from shared import ThemedComponents
    from shared.widgets.task_editor import TaskEditor
    from shared.widgets.progress_editor import ProgressEditor


class WidgetsContainer:
    """
    Central container for all reusable widget editors.
    
    This class creates and stores shared, reusable widget controllers such as
    TaskEditor and ProgressEditor so they can be accessed from anywhere in the app
    without crowding the main application with dozens of attributes.

    Example:
        widgets.task_editor.open(task_id)
        widgets.progress_editor.open(pb_id)
    """

    def __init__(self, main_window, model, popup_stack):
        self.task_editor = TaskEditor(main_window, model, popup_stack)
        self.progress_editor = ProgressEditor(main_window, model, popup_stack)

    def register_with_popup_stack(self):
        """Register all editors that require popup stack extractors."""
        if self.task_editor.popup_stack:
            self.task_editor.register_with_popup_stack()
        if self.progress_editor.popup_stack:
            self.progress_editor.register_with_popup_stack()
