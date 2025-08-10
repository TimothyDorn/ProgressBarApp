import tkinter as tk
from tkinter import ttk, messagebox
import re

try:
    from ..utils import (
        advanced_validate_expression, format_expression_readable,
        tokenize_expression, tokens_to_id_expression
    )
    from ..shared import ThemedComponents, ItemOperationsMixin
except ImportError:
    from utils import (
        advanced_validate_expression, format_expression_readable,
        tokenize_expression, tokens_to_id_expression
    )
    from shared import ThemedComponents, ItemOperationsMixin


class TaskWidgets(ItemOperationsMixin):
    """
    Handles all task-related UI components and interactions for the Tasks page.

    This class now delegates all task editing popup functionality to the
    TaskEditor class in shared/widgets/task_editor.py.

    Responsibilities:
    - Render the main Tasks page with task rows and controls.
    - Handle creation, archiving, and reordering of tasks.
    - Launch TaskEditor for creating or editing tasks.
    """

    def __init__(self, main_window, model, widgets):
        self.main_window = main_window
        self.model = model
        self.widgets = widgets
        self.themed = ThemedComponents(main_window)

        # Initialize the operations mixin
        self.__init_operations__(main_window, model)

        # Popup stack manager will be set by main app coordinator
        self.popup_stack = None

        # # Create TaskEditor instance (popup logic)
        # self.task_editor = TaskEditor(main_window, model, None)  # popup_stack will be assigned later

    def show_tasks(self):
        """Render all tasks with progress bar styling."""
        self.main_window.clear_content()
        self.model.update_derived_fields()

        df = self.model.get_tasks(archived=False)
        q = (getattr(self.main_window, "current_filter", "") or "").strip().lower()
        if q:
            df = df[df["Name"].str.lower().str.contains(q, na=False)]

        for _, row in df.iterrows():
            row_idx = df.index.get_loc(_)
            self.render_task_row(row, row_idx, df)
        
        # Add Task Button (bottom right)
        btn_frame = self.themed.create_frame(self.main_window.content_frame)
        btn_frame.pack(fill="x", pady=20)
        ttk.Button(btn_frame, text="+ Add Task", command=self.show_create_task_dialog, 
                style="Flat.TButton").pack(side="right", padx=10)
    
    def render_task_row(self, row, row_idx, task_df):
        """Render a single task row with progress bar styling."""
        tid = row["ID"]
        name = row["Name"]
        status = row["Evaluated Complete"]
        driven = row["Driven"]

        # === Outer row frame (holds everything)
        row_frame = self.themed.create_frame(self.main_window.content_frame)
        row_frame.pack(fill="x", pady=5, padx=10)

        # === Main container: everything except left indent
        task_frame = self.themed.create_frame(row_frame)
        task_frame.pack(side="left", fill="x", expand=True)

        # === ID and completion in a horizontal layout
        content_row = self.themed.create_frame(task_frame)
        content_row.pack(fill="x")

        # ID label (fixed width, consistent with progress bars)
        id_label = self.themed.create_label(content_row, text=f"{tid}", width=6, anchor="w",
                                        font=("Segoe UI", 12))
        id_label.pack(side="left", padx=(0, 10))

        # Completion status or manual checkbox
        if driven:
            status_icon = "✅" if status else "❌"
            label = self.themed.create_label(content_row, text=f"{status_icon} {name} (auto)",
                                            font=("Segoe UI", 12))
            label.pack(side="left")
        else:
            var = tk.BooleanVar(value=bool(row["Complete"]))
            cb = tk.Checkbutton(content_row, text=name, variable=var,
                                command=lambda tid=tid, v=var: self.handle_toggle_task_complete(tid, v, self.main_window.refresh_current_view),
                                font=("Segoe UI", 12), bg=self.main_window.THEME_BG, 
                                fg=self.main_window.TEXT_COLOR,
                                activebackground=self.main_window.THEME_BG, 
                                selectcolor=self.main_window.THEME_BG)
            cb.pack(side="left")

        # Add spacer to push buttons to the right
        spacer = self.themed.create_frame(content_row, width=50)
        spacer.pack(side="left")

        # === Right-side buttons (Edit, Archive, Dependencies, Up, Down)
        buttons_frame = self.themed.create_frame(content_row)
        buttons_frame.pack(side="right", padx=(20, 0), anchor="e")

        # --- Edit button
        ttk.Button(buttons_frame, text="Edit",
                command=lambda: self.edit_task_dialog(tid),
                style="Sleek.TButton").pack(side="left", padx=5)

        # --- Dependencies button
        ttk.Button(buttons_frame, text="Dependencies",
                command=lambda: self.show_task_dependencies_dialog(tid),
                style="Sleek.TButton").pack(side="left", padx=5)

        # --- Archive button
        ttk.Button(buttons_frame, text="Archive",
                command=lambda: self.handle_archive_item(tid, self.main_window.refresh_current_view),
                style="Sleek.TButton").pack(side="left", padx=5)

        # --- Up/Down arrow buttons (matching progress bar style)
        all_ids = list(task_df["ID"])
        if tid in all_ids:
            idx = all_ids.index(tid)
            above_id = all_ids[idx - 1] if idx > 0 else None
            below_id = all_ids[idx + 1] if idx < len(all_ids) - 1 else None
        else:
            above_id = below_id = None

        # Up arrow (fixed width even if hidden)
        up_frame = self.themed.create_frame(buttons_frame, width=30, height=28)
        up_frame.pack_propagate(False)
        up_frame.pack(side="left", padx=2)
        up_btn = ttk.Button(up_frame, text="▲", width=2,
                            style="Arrow.TButton",
                            command=(lambda: self.main_window.swap_ranks(tid, above_id)) if above_id else None,
                            state="normal" if above_id else "disabled")
        up_btn.pack()

        # Down arrow (fixed width even if hidden)
        down_frame = self.themed.create_frame(buttons_frame, width=30, height=28)
        down_frame.pack_propagate(False)
        down_frame.pack(side="left", padx=2)
        down_btn = ttk.Button(down_frame, text="▼", width=2,
                            style="Arrow.TButton",
                            command=(lambda: self.main_window.swap_ranks(tid, below_id)) if below_id else None,
                            state="normal" if below_id else "disabled")
        down_btn.pack()

    def show_create_task_dialog(self):
        """
        Create a new task and open its editor using the popup stack.
        """
        if not self.popup_stack:
            print("[ERROR] Popup stack not initialized")
            return
        # create_new_task(self.main_window, self.model, self.popup_stack, self.edit_task_dialog, driven=True)
        self.widgets.task_editor.create_new()

    def edit_task_dialog(self, task_id, is_new=False):
        """
        Unified entry point for launching the task editor popup.
        Delegates to TaskEditor in WidgetsContainer so it can be accessed from anywhere.
        """
        # self.widgets.task_editor.open(task_id, is_new=is_new)
        self.widgets.task_editor.edit_existing(task_id)

    def show_task_dependencies_dialog(self, task_id):
        """Show a readable version of a task's SubItems boolean expression."""
        row = self.model.get_item_by_id(task_id)
        if row is None:
            return
            
        expr = str(row.get("SubItems", "")).strip()
        id_to_name = self.model.get_task_id_to_name_map()
        expr_readable = format_expression_readable(expr, id_to_name)

        top = tk.Toplevel(self.main_window.root)
        top.configure(bg=self.main_window.THEME_BG)
        top.title(f"Dependencies for: {row['Name']}")
        top.geometry("500x200")

        self.themed.create_label(top, text="Completion depends on:", font=("Helvetica", 12)).pack(pady=10)

        tk.Message(top, text=expr_readable, width=460, font=("Helvetica", 11),
                   bg=self.main_window.THEME_BG, fg=self.main_window.TEXT_COLOR).pack(padx=20, pady=10)
        
        ttk.Button(top, text="Close", command=top.destroy, style="Flat.TButton").pack(pady=10)

