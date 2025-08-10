import tkinter as tk
from tkinter import ttk

# --- Project imports with safe try/except ---
try:
    # Go up two levels from shared/widgets to reach project root
    from ...utils import (
        tokenize_expression,
        tokens_to_id_expression,
        format_expression_readable,
        extract_task_ids_from_expr,
        advanced_validate_expression
    )
    from .. import ThemedComponents
except ImportError:
    from utils import (
        tokenize_expression,
        tokens_to_id_expression,
        format_expression_readable,
        extract_task_ids_from_expr,
        advanced_validate_expression
    )
    from shared import ThemedComponents

# try:
#     from ..creation_helpers import create_new_task
# except ImportError:
#     from shared.creation_helpers import create_new_task



class TaskEditor:
    """
    Popup widget for editing a single Task's properties, dependencies, and logic.

    Responsibilities:
    - Render a Tkinter toplevel window for task editing.
    - Provide live validation of boolean SubItems logic.
    - Allow creation of new subtasks from within the editor.
    - Save intermediate edits to PopupStackManager temporary storage.
    - Return extracted data to the PopupStackManager via extract_temp_data().
    
    This class is reusable and can be launched from:
    - Task list page (task_widgets.py)
    - Progress bar page (progress_widgets.py)
    - Archive view (dialogs.py)
    - Any future feature that needs to edit a task
    """

    def __init__(self, main_window, model, popup_stack):
        """
        Args:
            main_window: MainWindow instance for theme/colors and root window.
            model: TaskTrackerModel instance for accessing/modifying data.
            popup_stack: PopupStackManager instance for popup lifecycle control.
        """
        self.main_window = main_window
        self.model = model
        self.popup_stack = popup_stack
        self.themed = ThemedComponents(main_window)

    def extract_temp_data(self, task_id):
        """
        Extract current expression and form data from the task popup.
        Called by PopupStackManager to auto-save before switching popups.
        """
        try:
            # Only return data if we are currently editing this task
            if getattr(self, "_current_task_id", None) != task_id:
                return {}

            expr_ids = tokens_to_id_expression(
                self._current_token_list,
                self._current_available_name_to_id
            )

            return {
                "Name": self._current_name_var.get().strip(),
                "SubItems": expr_ids,
                "Driven": self._current_is_driven.get(),
                "Type": "Task"
            }
        except Exception as e:
            print(f"[DEBUG] Failed to extract task popup data for {task_id}: {e}")
            return {}

    def register_with_popup_stack(self):
        """
        Register this TaskEditor with the PopupStackManager so that
        its extract_temp_data() method is called automatically for Task popups.
        """
        if self.popup_stack:
            self.popup_stack.register_extractor("Task", self.extract_temp_data)

    def create_new(self, driven=False):
        """
        Create a new task, add it to the popup stack, and open it in the editor.
        """
        if not self.popup_stack:
            print("[ERROR] Popup stack not initialized")
            return

        # Reserve a new ID & default data
        new_id, new_data = self.model.create_new_task_for_popup(self.popup_stack)
        # Allow overriding driven state if needed
        new_data["Driven"] = driven

        # Save initial data to temp storage
        self.popup_stack.save_temp_data(new_id, new_data)

        # Push this editor onto the stack in 'new' mode
        self.popup_stack.push(
            item_id=new_id,
            item_type="Task",
            is_new=True,
            popup_func=self.open
        )

    def edit_existing(self, task_id):
        """
        Edit an existing task by pushing it onto the popup stack and opening it.
        """
        if not self.popup_stack:
            print("[ERROR] Popup stack not initialized")
            return

        self.popup_stack.push(
            item_id=task_id,
            item_type="Task",
            is_new=False,
            popup_func=self.open
        )



    def open(self, task_id, is_new=False):
        """Open the Task Editor popup for the given task."""
        # === Load Data ===
        temp_data = self.popup_stack.get_temp_data(task_id) if self.popup_stack else None
        if temp_data:
            row_data = temp_data
        else:
            existing_item = self.model.get_item_by_id(task_id)
            row_data = existing_item.to_dict() if existing_item is not None else {}

        name_var = tk.StringVar(value=row_data.get("Name", f"Task {task_id}"))
        # is_driven = tk.BooleanVar(value=bool(row_data.get("Driven", False)))
        if is_new and not temp_data:
            # Brand new task with no saved state yet
            is_driven = tk.BooleanVar(value=False)
        else:
            # Existing task or new task with temp data — load its driven value
            is_driven = tk.BooleanVar(value=bool(row_data.get("Driven", False)))
        raw_expr = str(row_data.get("SubItems", "")).strip()

        id_to_name = self.model.get_task_id_to_name_map()
        name_to_id = self.model.get_task_name_to_id_map()
        unarchived_tasks = self.model.get_tasks(archived=False)
        available_tasks = {int(r["ID"]): r["Name"] for _, r in unarchived_tasks.iterrows() if int(r["ID"]) != task_id}
        available_name_to_id = {v: k for k, v in available_tasks.items()}

        token_list = tokenize_expression(raw_expr, id_to_name)
        expression = tk.StringVar(value=" ".join(token_list))

        expanded_tasks = set()

        # Store references for extract_temp_data()
        self._current_task_id = task_id
        self._current_name_var = name_var
        self._current_is_driven = is_driven
        self._current_token_list = token_list
        self._current_available_name_to_id = available_name_to_id

        # === Create Toplevel ===
        top = tk.Toplevel(self.main_window.root)
        top.title(f"Edit Task {task_id}")
        top.geometry("1125x550")
        top.configure(bg=self.main_window.THEME_BG)
        if self.popup_stack:
            self.popup_stack.current_popup_window = top
        top.protocol("WM_DELETE_WINDOW", lambda: self.popup_stack.pop_and_cancel() if self.popup_stack else top.destroy())
        if hasattr(self.main_window, 'setup_popup_scrolling'):
            self.main_window.setup_popup_scrolling(top)

        # === Define Nested Callback Functions ===
        def update_expr_display():
            expression.set(" ".join(token_list))
            validate_live()

        def insert_token(token):
            if not is_driven.get():
                return
            token_list.append(token)
            update_expr_display()

        def delete_last_token():
            if not is_driven.get() or not token_list:
                return
            token_list.pop()
            update_expr_display()

        def validate_live():
            if not is_driven.get():
                result_label.config(text="(Manual task – logic ignored)", fg="#999999")
                return True
            expr = tokens_to_id_expression(token_list, available_name_to_id)
            valid_ids = set(available_tasks.keys())
            valid, msg = advanced_validate_expression(expr, valid_ids)
            if not expr.strip():
                msg = "(No logic entered yet)"
            result_label.config(text=msg, fg="green" if valid else "red")
            return valid

        def save_expression():
            expr_ids = tokens_to_id_expression(token_list, available_name_to_id)
            task_name = name_var.get().strip() or f"Task {task_id}"

            # Revalidate before saving
            is_task_driven = is_driven.get()
            if is_task_driven:
                valid_ids = set(available_tasks.keys())
                valid, _ = advanced_validate_expression(expr_ids, valid_ids)
                if not valid:
                    is_task_driven = False

            save_data = {
                "Name": task_name,
                "SubItems": expr_ids,
                "Driven": is_task_driven,
                "Type": "Task"
            }
            if self.popup_stack:
                self.popup_stack.save_temp_data(task_id, save_data)

                if self.popup_stack.stack and self.popup_stack.stack[-1]["item_id"] == task_id:
                    if self.popup_stack.stack[-1]["is_new"]:
                        print(f"[POPUP] Committing new task {task_id} to model")
                        self.model.add_task_from_popup(task_id, save_data)
                    else:
                        print(f"[POPUP] Updating existing task {task_id} in model")
                        self.model.update_task_subitems(
                            task_id,
                            save_data["Name"],
                            save_data["SubItems"],
                            save_data["Driven"]
                        )

                self.popup_stack.pop_and_save()
            else:
                self.model.update_task_subitems(task_id, task_name, expr_ids, is_task_driven)
                top.destroy()
                self.main_window.show_tasks()

        def cancel_editor():
            if self.popup_stack:
                self.popup_stack.pop_and_cancel()
            else:
                top.destroy()

        # === Create Header: Name + Driven ===
        result_label = tk.Label(top)  # Placeholder for now
        expr_display = tk.Message(top, textvariable=expression, width=500)
        self.create_task_editor_header(top, name_var, is_driven, expression, expr_display, result_label, validate_expr_callback=validate_live)
        layout_refs = self.create_task_editor_main_frame(
            parent=top, 
            task_id=task_id, 
            name_var=name_var,                                      
            is_driven=is_driven, 
            expression=expression, 
            token_list=token_list,
            available_tasks=available_tasks, 
            available_name_to_id=available_name_to_id,
            expanded_tasks=expanded_tasks, 
            insert_token_callback=insert_token,
            delete_last_token_callback=delete_last_token, 
            validate_expr_callback=validate_live,
            save_callback=save_expression, 
            cancel_callback=cancel_editor
        )
        scroll_frame = layout_refs["scroll_frame"]
        result_label = layout_refs["result_label"]
        expr_display = layout_refs["expr_display"]
        self.refresh_task_list(
            scroll_frame=scroll_frame,
            task_id=task_id,
            available_tasks=available_tasks,
            expanded_tasks=expanded_tasks,
            token_list=token_list,
            insert_token_callback=insert_token,
            validate_expr_callback=validate_live
        )
        # Force label update based on current Driven state after UI is built
        if is_driven.get():
            validate_live()
        else:
            result_label.config(text="(Manual task – logic ignored)", fg="#999999")

    def create_task_editor_header(self, parent, name_var, is_driven, expression, expr_display, result_label, validate_expr_callback):
        """
        Add task name field, driven toggle, and warning label.
        Hook up driven toggle to disable logic editing.
        """
        self.themed.create_label(parent, text="Task Name:", font=("Helvetica", 12)).pack(pady=(10, 2))
        name_entry = tk.Entry(parent, textvariable=name_var, font=("Helvetica", 12))
        name_entry.pack(padx=20, pady=(0, 10), fill="x")

        driven_frame = self.themed.create_frame(parent)
        driven_frame.pack(fill="x", padx=20)

        def on_toggle_driven():
            expr_display.config(fg=self.main_window.TEXT_COLOR if is_driven.get() else "#888888")
            if not is_driven.get():
                result_label.config(
                    text="(Manual task – logic ignored)",
                    fg="gray"
                )
            else:
                # If driven is checked, immediately validate logic and update label
                validate_expr_callback()

        tk.Checkbutton(
            driven_frame,
            text="Driven (depends on logic)",
            variable=is_driven,
            font=("Helvetica", 11),
            bg=self.main_window.THEME_BG,
            fg=self.main_window.TEXT_COLOR,
            activebackground=self.main_window.THEME_BG,
            selectcolor=self.main_window.THEME_BG,
            command=on_toggle_driven
        ).pack(side="left", anchor="w")

        self.themed.create_label(
            driven_frame,
            text="⚠️ This logic will be ignored if the task is undriven.",
            font=("Helvetica", 10, "italic"),
            fg="#ffcc00"
        ).pack(side="left", padx=10)

        on_toggle_driven()


    def create_task_editor_main_frame(
        self, parent, task_id, name_var, is_driven, expression, token_list,
        available_tasks, available_name_to_id, expanded_tasks,
        insert_token_callback, delete_last_token_callback,
        validate_expr_callback, save_callback, cancel_callback
    ):
        """
        Create the full horizontal layout with 3 panels:
        - Task selector (left)
        - Logic buttons (center)
        - Expression preview (right)
        """
        main_frame = self.themed.create_frame(parent)
        main_frame.pack(fill="both", expand=True)

        # === Left Panel ===
        left_panel = self.themed.create_frame(main_frame)
        left_panel.pack(side="left", fill="y", padx=(10, 5), pady=10)

        def create_sub_task():
            if not self.popup_stack:
                print("[ERROR] Popup stack not initialized")
                return
            self.create_new()

        tk.Button(
            left_panel,
            text="+ New SubTask",
            command=create_sub_task,
            font=("Helvetica", 10),
            bg="#4CAF50",
            fg="white",
            relief="flat",
            padx=10
        ).pack(pady=(0, 5), fill="x")

        # Scrollable task list
        list_canvas = tk.Canvas(left_panel, bg=self.main_window.THEME_BG, highlightthickness=0, width=350)
        list_scroll = ttk.Scrollbar(
            left_panel,
            orient="vertical",
            command=list_canvas.yview,
            style="Dark.Vertical.TScrollbar"
        )
        scroll_frame = self.themed.create_frame(list_canvas)

        list_canvas.configure(yscrollcommand=list_scroll.set)
        list_scroll.pack(side="right", fill="y")
        list_canvas.pack(side="left", fill="both", expand=True)
        list_canvas.create_window((0, 0), window=scroll_frame, anchor="nw")

        scroll_frame.bind("<Configure>", lambda e: list_canvas.configure(scrollregion=list_canvas.bbox("all")))

        list_canvas.bind("<Enter>", lambda e: list_canvas.bind_all(
            "<MouseWheel>",
            lambda ev: list_canvas.yview_scroll(int(-1 * (ev.delta / 120)), "units")
        ))
        list_canvas.bind("<Leave>", lambda e: list_canvas.unbind_all("<MouseWheel>"))

        # === Center Panel ===
        center_panel = self.themed.create_frame(main_frame)
        center_panel.pack(side="left", fill="y", padx=(10, 10), pady=10)

        self.themed.create_label(center_panel, text="Operators:", font=("Helvetica", 12)).pack(pady=(0, 4))
        for op in ["AND", "OR", "NOT", "(", ")"]:
            ttk.Button(
                center_panel,
                text=op,
                width=6,
                command=lambda l=op: insert_token_callback(l),
                style="Flat.TButton"
            ).pack(pady=2)
        ttk.Button(
            center_panel,
            text="⌫ Backspace",
            command=delete_last_token_callback,
            style="Flat.TButton"
        ).pack(pady=(20, 0))

        # === Right Panel ===
        right_panel = self.themed.create_frame(main_frame)
        right_panel.pack(side="left", fill="both", expand=True, padx=(5, 10), pady=10)

        self.themed.create_label(
            right_panel,
            text="Live Expression Preview:",
            font=("Helvetica", 12)
        ).pack(anchor="w", pady=(0, 2))
        expr_display = tk.Message(
            right_panel,
            textvariable=expression,
            width=500,
            font=("Helvetica", 11),
            bg=self.main_window.THEME_BG,
            fg=self.main_window.TEXT_COLOR
        )
        expr_display.pack(fill="both", expand=True, padx=5, pady=5)

        result_label = self.themed.create_label(right_panel, text="", font=("Helvetica", 10))
        result_label.pack(pady=5)

        button_frame = self.themed.create_frame(right_panel)
        button_frame.pack(pady=10)

        ttk.Button(
            button_frame,
            text="Save",
            command=save_callback,
            style="Flat.TButton"
        ).pack(side="left", padx=(0, 10))
        ttk.Button(
            button_frame,
            text="Cancel",
            command=cancel_callback,
            style="Flat.TButton"
        ).pack(side="left")

        return {
            "scroll_frame": scroll_frame,
            "expr_display": expr_display,
            "result_label": result_label,
            "main_frame": main_frame
        }
    
    def refresh_task_list(self, scroll_frame, task_id, available_tasks, expanded_tasks,
                      token_list, insert_token_callback, validate_expr_callback):
        """
        Redraw the list of available tasks for use in the logic builder.
        """
        # Clear the scroll frame
        for widget in scroll_frame.winfo_children():
            widget.destroy()

        def render_task_row(tid, indent=0, visited=None):
            if visited is None:
                visited = set()

            if tid == task_id or tid in visited:
                return  # skip self or circular refs

            visited.add(tid)

            row = self.model.get_item_by_id(tid)
            if row is None or row["Type"] != "Task":
                return

            is_driven = bool(row.get("Driven", False))
            task_name = row.get("Name", f"Task {tid}")
            subitems = row.get("SubItems", "")
            children = extract_task_ids_from_expr(subitems)

            row_frame = self.themed.create_frame(scroll_frame)
            row_frame.pack(fill="x", padx=10 + indent * 20, pady=2)

            # if children:
            #     symbol = "▼" if tid in expanded_tasks else "▶"
            #     btn = ttk.Button(
            #         row_frame,
            #         text=symbol,
            #         width=2,
            #         command=lambda t=tid: toggle_expand(t),
            #         style="Minimal.TButton"
            #     )
            #     btn.pack(side="left", padx=(0, 5))
            # else:
            #     spacer = self.themed.create_frame(row_frame, width=20)
            #     spacer.pack(side="left")
            if is_driven and children:
                symbol = "▼" if tid in expanded_tasks else "▶"
                btn = ttk.Button(
                    row_frame,
                    text=symbol,
                    width=2,
                    command=lambda t=tid: toggle_expand(t),
                    style="Minimal.TButton"
                )
                btn.pack(side="left", padx=(0, 5))
            else:
                spacer = self.themed.create_frame(row_frame, width=20)
                spacer.pack(side="left")


            # icon = "✓" if is_driven else "→"
            # icon_color = "#66ff66" if is_driven else "#cccccc"
            # self.themed.create_label(
            #     row_frame,
            #     text=icon,
            #     fg=icon_color,
            #     font=("Helvetica", 10)
            # ).pack(side="left", padx=(0, 5))

            # btn = ttk.Button(
            #     row_frame,
            #     text=task_name,
            #     command=lambda name=task_name: insert_token_callback(name),
            #     style="Flat.TButton"
            # )
            # btn.pack(side="left", anchor="w")
            evaluated_complete = bool(row.get("Evaluated Complete", False))

            # Create the task name button
            btn = ttk.Button(
                row_frame,
                text=task_name,
                command=lambda name=task_name: insert_token_callback(name),
                style="Flat.TButton"
            )
            btn.pack(side="left", anchor="w")

            # Add status icon to the RIGHT if driven
            if is_driven:
                status_icon = "✅" if evaluated_complete else "❌"
                status_color = "#66ff66" if evaluated_complete else "#ff6666"
                self.themed.create_label(
                    row_frame,
                    text=status_icon,
                    fg=status_color,
                    font=("Helvetica", 10)
                ).pack(side="right", padx=(5, 0))

            if is_driven:
                id_to_name = self.model.get_task_id_to_name_map()
                readable = format_expression_readable(subitems, id_to_name)
                btn.tooltip_text = f"Depends on: {readable}"
                btn.bind("<Enter>", lambda e, b=btn: b.configure(text=f"{task_name} - {readable[:60]}..."))
                btn.bind("<Leave>", lambda e, b=btn: b.configure(text=task_name))

            # Recurse
            if tid in expanded_tasks:
                for child_id in sorted(children):
                    if child_id in available_tasks:
                        render_task_row(child_id, indent + 1, visited=visited.copy())

        def toggle_expand(tid):
            if tid in expanded_tasks:
                expanded_tasks.remove(tid)
            else:
                expanded_tasks.add(tid)
            self.refresh_task_list(
                scroll_frame, task_id, available_tasks,
                expanded_tasks, token_list,
                insert_token_callback, validate_expr_callback
            )

        for tid in sorted(available_tasks.keys()):
            render_task_row(tid, visited=set())


    

    # def register_with_popup_stack(self):
    #     """
    #     Register this TaskEditor with the PopupStackManager so that
    #     its extract_temp_data() method is called automatically.
    #     """
    #     if self.popup_stack:
    #         self.popup_stack.register_extractor("Task", self.extract_temp_data)

