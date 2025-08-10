import tkinter as tk
from tkinter import ttk
import pandas as pd
import re

try:
    from ..utils import format_expression_readable
    from ..shared import ThemedComponents, ItemOperationsMixin #, create_new_progress_bar
    from ..shared.ui_components import CustomProgressBar
except ImportError:
    from utils import format_expression_readable
    from shared import ThemedComponents, ItemOperationsMixin #, create_new_progress_bar
    from shared.ui_components import CustomProgressBar

# from shared.creation_helpers import create_new_task
# from shared.widgets.progress_editor import ProgressEditor



class ProgressWidgets(ItemOperationsMixin):
    """
    Handles all progress bar related UI components and interactions.
    Refactored to use shared components and eliminate duplication.
    """
    
    def __init__(self, main_window, model, widgets):
        self.main_window = main_window
        self.model = model
        self.widgets = widgets
        self.themed = ThemedComponents(main_window)
        
        # Initialize the operations mixin
        self.__init_operations__(main_window, model)

        self.popup_stack = None
    
    def show_progress(self):
        self.main_window.clear_content()
        self.model.update_derived_fields()

        df = self.model.get_progress_bars(archived=False)
        q = (getattr(self.main_window, "current_filter", "") or "").strip().lower()
        if q:
            df = df[df["Name"].str.lower().str.contains(q, na=False)]

        for _, row in df.iterrows():
            self.render_pb_row(row["ID"])

        # Add Progress Bar Button (bottom right)
        btn_frame = self.themed.create_frame(self.main_window.content_frame)
        btn_frame.pack(fill="x", pady=20)
        ttk.Button(btn_frame, text="+ Add Progress Bar", command=self.show_create_progress_bar_dialog, 
                  style="Flat.TButton").pack(side="right", padx=10)
    
    def render_pb_row(self, pb_id, indent=0, archived=False):
        """Render a single progress bar row, recursively showing sub-bars and sub-tasks."""
        try:
            row = self.model.get_item_by_id(pb_id)
        except (IndexError, TypeError):
            return  # Invalid ID

        if row is None or row["Type"] != "ProgressBar":
            return  # Ensure we only process progress bars here

        is_expanded = pb_id in self.main_window.expanded_pbs

        # === Outer row frame (holds everything)
        row_frame = self.themed.create_frame(self.main_window.content_frame)
        row_frame.pack(fill="x", pady=5, padx=10 + indent * 20)

        # === Main container: everything except left indent
        pb_frame = self.themed.create_frame(row_frame)
        pb_frame.pack(side="left", fill="x", expand=True)

        # === Title label
        name_label = self.themed.create_label(pb_frame, text=row["Name"],
                                      font=("Segoe UI", 12), anchor="w")
        name_label.pack(fill="x", padx=(0, 10), pady=(0, 2))

        # === Bar row: expand toggle, bar, %, buttons
        bar_row = self.themed.create_frame(pb_frame)
        bar_row.pack(fill="x")

        # Expand/collapse triangle
        symbol = "▼" if is_expanded else "▶"
        expand_btn = ttk.Button(bar_row, text=symbol,
                                command=lambda tid=pb_id: self.main_window.toggle_pb_expand(tid),
                                style="Minimal.TButton", width=2)
        expand_btn.pack(side="left", padx=(0, 8))

        # Progress bar
        progress_value = row["Progress (%)"]
        if pd.isna(progress_value) or not isinstance(progress_value, (int, float)):
            progress_value = 0
        bar = CustomProgressBar(bar_row, percent=progress_value)
        bar.pack(side="left", padx=(0, 10))

        # Percentage label
        try:
            percent_label = self.themed.create_label(bar_row, text=f"{int(progress_value)}%",
                                                    font=("Segoe UI", 10))
        except (ValueError, TypeError):
            percent_label = self.themed.create_label(bar_row, text="0%", font=("Segoe UI", 10))
        percent_label.pack(side="left", padx=8)

        # Add spacer 
        spacer = self.themed.create_frame(bar_row, width=150)
        spacer.pack(side="left")

        # === Right-side buttons (Edit, Archive, Up, Down)
        buttons_frame = self.themed.create_frame(bar_row)
        buttons_frame.pack(side="right", padx=(20, 0), anchor="e")

        # --- Edit button
        ttk.Button(
            buttons_frame,
            text="Edit",
            command=lambda: self.edit_progress_bar_dialog(pb_id),
            style="Sleek.TButton"
        ).pack(side="left", padx=5)



        # --- Archive or Unarchive/Delete
        if not row["Archived"]:
            ttk.Button(buttons_frame, text="Archive",
                    command=lambda: self.handle_archive_item(pb_id, self.main_window.update_and_redraw),
                    style="Sleek.TButton").pack(side="left", padx=5)
        else:
            ttk.Button(buttons_frame, text="Unarchive",
                    command=lambda: self.handle_unarchive_item(pb_id, self.main_window.update_and_redraw),
                    style="Sleek.TButton").pack(side="left", padx=5)
            ttk.Button(buttons_frame, text="Delete",
                    command=lambda: self.handle_delete_item_permanently(pb_id, self.main_window.update_and_redraw),
                    style="Sleek.TButton").pack(side="left", padx=5)

        # --- Up/Down arrow buttons (only if not archived)
        top_ids = list(self.model.get_progress_bars(archived=archived).sort_values(by="Rank")["ID"])
        if pb_id in top_ids:
            idx = top_ids.index(pb_id)
            above_id = top_ids[idx - 1] if idx > 0 else None
            below_id = top_ids[idx + 1] if idx < len(top_ids) - 1 else None
        else:
            above_id = below_id = None  # Avoid error in archive view

        # Up arrow (fixed width even if hidden)
        up_frame = self.themed.create_frame(buttons_frame, width=30, height=28)
        up_frame.pack_propagate(False)
        up_frame.pack(side="left", padx=2)
        up_btn = ttk.Button(up_frame, text="▲", width=2,
                            style="Arrow.TButton",
                            command=(lambda: self.smart_swap_ranks(pb_id, above_id)) if above_id else None,
                            state="normal" if above_id else "disabled")
        up_btn.pack()

        # Down arrow (fixed width even if hidden)
        down_frame = self.themed.create_frame(buttons_frame, width=30, height=28)
        down_frame.pack_propagate(False)
        down_frame.pack(side="left", padx=2)
        down_btn = ttk.Button(down_frame, text="▼", width=2,
                            style="Arrow.TButton",
                            command=(lambda: self.smart_swap_ranks(pb_id, below_id)) if below_id else None,
                            state="normal" if below_id else "disabled")
        down_btn.pack()

        # === Render children if expanded
        if is_expanded:
            self.render_pb_children(pb_id, indent)

    def smart_swap_ranks(self, id1, id2):
        """Swap ranks with smart refresh to avoid unnecessary re-renders."""
        changed = self.model.swap_ranks(id1, id2)
        if changed:
            self.main_window.batch_refresh()
        # If nothing changed, no refresh needed
    
    def render_pb_children(self, pb_id, indent):
        """Render the children of a progress bar."""
        row = self.model.get_item_by_id(pb_id)
        subitems = row["SubItems"]
        if isinstance(subitems, str):
            children = []
            for item in subitems.split(";"):
                if ":" not in item:
                    continue
                try:
                    sub_id_str, weight_str = item.split(":")
                    sub_id = int(sub_id_str.strip())
                    weight = int(weight_str.strip())
                    sub_row = self.model.get_item_by_id(sub_id)
                    if sub_row is not None:
                        children.append((sub_row, weight))
                except Exception as e:
                    print(f"[WARN] Invalid subitem '{item}': {e}")

            for sub_row, weight in sorted([c for c in children if c[0]["Type"] == "ProgressBar"], key=lambda x: x[0]["Rank"]):
                self.render_pb_row(sub_row["ID"], indent + 1)

            for sub_row, weight in sorted([c for c in children if c[0]["Type"] == "Task"], key=lambda x: x[0]["Rank"]):
                self.render_task_child(sub_row, weight, indent + 1)
    
    def render_task_child(self, sub_row, weight, indent):
        """Render a task that is a child of a progress bar."""
        task_frame = self.themed.create_frame(self.main_window.content_frame)
        task_frame.pack(fill="x", padx=10 + indent * 20, pady=2)
        name = sub_row["Name"]

        if sub_row["Driven"]:
            status_icon = "✅" if sub_row["Evaluated Complete"] else "❌"
            symbol = "▼" if sub_row["ID"] in self.main_window.expanded_pbs else "▶"
            ttk.Button(task_frame, text=symbol,
                    command=lambda tid=sub_row["ID"]: self.main_window.toggle_pb_expand(tid),
                    style="Minimal.TButton", width=2).pack(side="left", padx=(0, 5))

            label_frame = self.themed.create_frame(task_frame)
            label_frame.pack(side="left", fill="x", expand=True)

            self.themed.create_label(label_frame,
                                    text=f"{status_icon} {name} ({weight})",
                                    font=("Segoe UI", 12)).pack(side="left", anchor="w")

            # ttk.Button(label_frame, text="Edit",
            #         command=lambda tid=sub_row["ID"]: self.popup_stack.push(
            #             item_id=tid,
            #             item_type="Task",
            #             is_new=False,
            #             popup_func=self.widgets.task_editor.open
            #         ),
            #         style="Sleek.TButton").pack(side="left", padx=5)
            ttk.Button(label_frame, text="Edit",
                    command=lambda: self.widgets.task_editor.edit_existing(sub_row["ID"]),
                    style="Sleek.TButton").pack(side="left", padx=5)

        else:
            var = tk.BooleanVar(value=bool(sub_row["Complete"]))
            manual_frame = self.themed.create_frame(task_frame)
            manual_frame.pack(side="left", fill="x", expand=True)

            cb = tk.Checkbutton(manual_frame,
                                text=f"{name} ({weight})",
                                variable=var,
                                command=lambda tid=sub_row["ID"], v=var: self.handle_toggle_task_complete(tid, v, self.main_window.refresh_current_view),
                                font=("Segoe UI", 12), bg=self.main_window.THEME_BG,
                                fg=self.main_window.TEXT_COLOR,
                                activebackground=self.main_window.THEME_BG,
                                selectcolor=self.main_window.THEME_BG)
            cb.pack(side="left", anchor="w")

            # ttk.Button(
            #     label_frame if sub_row["Driven"] else manual_frame,
            #     text="Edit",
            #     command=lambda tid=sub_row["ID"]: self.widgets.task_editor.open(tid, is_new=False),
            #     style="Sleek.TButton"
            # ).pack(side="left", padx=5)
            ttk.Button(label_frame if sub_row["Driven"] else manual_frame, text="Edit",
                command=lambda: self.widgets.task_editor.edit_existing(sub_row["ID"]),
                style="Sleek.TButton").pack(side="left", padx=5)


        if sub_row["Driven"] and sub_row["ID"] in self.main_window.expanded_pbs:
            self.render_driven_task_row(sub_row["ID"], indent + 1, row=sub_row)

    
    def render_driven_task_row(self, task_id, indent=0, row=None):
        """Recursively render a driven task and its logical sub-tasks."""
        if row is None:
            try:
                row = self.model.get_item_by_id(task_id)
            except (IndexError, TypeError):
                return

        if row is None:
            return

        task_frame = self.themed.create_frame(self.main_window.content_frame)
        task_frame.pack(fill="x", padx=10 + indent * 20, pady=2)

        expr = str(row.get("SubItems", "")).strip()
        id_to_name = self.model.get_task_id_to_name_map()
        expr_readable = format_expression_readable(expr, id_to_name)
        self.themed.create_label(task_frame, text=f"{row['Name']} (Driven) - {expr_readable}",
                                font=("Segoe UI", 11, "italic")).pack(side="left", anchor="w")

        tokens = set(re.findall(r'\b\d+\b', expr))
        for sid_str in tokens:
            try:
                sid = int(sid_str)
                if sid == task_id:
                    continue
                sub_row = self.model.get_item_by_id(sid)
                if sub_row is None or sub_row["Type"] != "Task":
                    continue

                sub_frame = self.themed.create_frame(self.main_window.content_frame)
                sub_frame.pack(fill="x", padx=10 + (indent + 1) * 20, pady=2)

                if sub_row["Driven"]:
                    status_icon = "✅" if sub_row["Evaluated Complete"] else "❌"
                    symbol = "▼" if sid in self.main_window.expanded_pbs else "▶"
                    ttk.Button(sub_frame, text=symbol,
                            command=lambda tid=sid: self.main_window.toggle_pb_expand(tid),
                            style="Minimal.TButton", width=2).pack(side="left", padx=(0, 5))
                    self.themed.create_label(sub_frame, text=f"{status_icon} {sub_row['Name']}",
                                            font=("Segoe UI", 11)).pack(side="left", anchor="w")

                    if sid in self.main_window.expanded_pbs:
                        self.render_driven_task_row(sid, indent + 2, row=sub_row)
                else:
                    var = tk.BooleanVar(value=bool(sub_row["Complete"]))
                    cb = tk.Checkbutton(sub_frame, text=sub_row["Name"], variable=var,
                                        command=lambda tid=sid, v=var: self.handle_toggle_task_complete(tid, v, self.main_window.refresh_current_view),
                                        font=("Segoe UI", 11), bg=self.main_window.THEME_BG,
                                        fg=self.main_window.TEXT_COLOR,
                                        activebackground=self.main_window.THEME_BG,
                                        selectcolor=self.main_window.THEME_BG)
                    cb.pack(side="left", anchor="w")
            except Exception as e:
                print(f"[WARN] Invalid subtask ID in driven task {task_id}: {e}")

    
    # === Progress Bar Operations ===

    def show_create_progress_bar_dialog(self):
        """Create a new progress bar and open its editor using the popup stack."""
        if not self.popup_stack:
            print("[ERROR] Popup stack not initialized")
            return
        # create_new_progress_bar(self.main_window, self.model, self.popup_stack, self.edit_progress_bar_dialog)
        self.widgets.progress_editor.create_new()

    def edit_progress_bar_dialog(self, pb_id, is_new=False):
        """
        Unified entry point for launching the progress editor popup.
        Delegates to ProgressEditor in WidgetsContainer so it can be accessed from anywhere.
        """
        # self.widgets.progress_editor.open(pb_id, is_new=is_new)
        self.widgets.progress_editor.edit_existing(pb_id)

