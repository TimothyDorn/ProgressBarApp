import tkinter as tk
from tkinter import ttk

try:
    from .. import ThemedComponents
    # from ..creation_helpers import create_new_task
except ImportError:
    from shared import ThemedComponents
    # from shared.creation_helpers import create_new_task


class ProgressEditor:
    """
    Popup widget for editing a single Progress Bar's properties and subitems.
    Handles live validation, sub-item management, and auto-saving via PopupStackManager.
    """

    def __init__(self, main_window, model, popup_stack=None):
        self.main_window = main_window
        self.model = model
        self.popup_stack = popup_stack
        self.themed = ThemedComponents(main_window)

        # Vars for extract_temp_data
        self._current_pb_id = None
        self._current_name_var = None
        self._current_check_vars = None
        self._current_weight_vars = None

    def register_with_popup_stack(self):
        if self.popup_stack:
            self.popup_stack.register_extractor("ProgressBar", self.extract_temp_data)

    def extract_temp_data(self, pb_id):
        try:
            if getattr(self, "_current_pb_id", None) != pb_id:
                return {}
            items = []
            for sid in self._current_check_vars:
                if self._current_check_vars[sid].get():
                    try:
                        w = int(self._current_weight_vars[sid].get())
                        if w > 0:
                            items.append(f"{sid}:{w}")
                    except:
                        continue
            return {
                "Name": self._current_name_var.get().strip(),
                "SubItems": ";".join(items),
                "Type": "ProgressBar"
            }
        except Exception as e:
            print(f"[DEBUG] Failed to extract progress bar popup data for {pb_id}: {e}")
            return {}
        
    def create_new(self):
        """
        Create a new progress bar, add it to the popup stack, and open it in the editor.
        """
        if not self.popup_stack:
            print("[ERROR] Popup stack not initialized")
            return

        # Reserve a new ID & default data
        new_id, new_data = self.model.create_new_progress_bar_for_popup(self.popup_stack)
        new_data["Name"] = f"New Progress Bar {new_id}"

        # Save initial data to temp storage
        self.popup_stack.save_temp_data(new_id, new_data)

        # Push this editor onto the stack in 'new' mode
        self.popup_stack.push(
            item_id=new_id,
            item_type="ProgressBar",
            is_new=True,
            popup_func=self.open
        )

    def edit_existing(self, pb_id):
        """
        Edit an existing progress bar by pushing it onto the popup stack and opening it.
        """
        if not self.popup_stack:
            print("[ERROR] Popup stack not initialized")
            return

        self.popup_stack.push(
            item_id=pb_id,
            item_type="ProgressBar",
            is_new=False,
            popup_func=self.open
        )


    def open(self, pb_id, is_new=False):
        """Open the Progress Bar Editor popup."""
        temp_data = self.popup_stack.get_temp_data(pb_id)

        # Ensure temp_data exists for new PBs so popup always opens
        if not temp_data and is_new:
            temp_data = {
                "ID": pb_id,
                "Type": "ProgressBar",
                "Name": f"Progress {pb_id}",
                "SubItems": "",
                "Archived": False,
                "Rank": self.model.get_next_rank("ProgressBar")
            }
            self.popup_stack.save_temp_data(pb_id, temp_data)

        row = temp_data or self.model.get_item_by_id(pb_id)
        if row is None:
            return

        name_var = tk.StringVar(value=row.get("Name", f"Progress {pb_id}"))

        # Parse weights from SubItems
        weight_map = {}
        if isinstance(row.get("SubItems"), str):
            for entry in row["SubItems"].split(";"):
                if ":" in entry:
                    sid, w = entry.split(":")
                    weight_map[int(sid.strip())] = int(w.strip())

        top = tk.Toplevel(self.main_window.root)
        if hasattr(self.main_window, 'setup_popup_scrolling'):
            self.main_window.setup_popup_scrolling(top)
        top.geometry("800x600")
        top.configure(bg=self.main_window.THEME_BG)
        top.title(f"Edit Progress Bar {pb_id}")
        self.popup_stack.current_popup_window = top
        top.protocol("WM_DELETE_WINDOW", lambda: self.popup_stack.pop_and_cancel())

        # Name field
        self.themed.create_label(top, text="Progress Bar Name:").pack(anchor="w", padx=20)
        tk.Entry(top, textvariable=name_var).pack(fill="x", padx=20, pady=(0, 10))

        # Scrollable panel for progress bars & tasks
        scroll_container = self.themed.create_frame(top)
        scroll_container.pack(fill="both", expand=True)

        scroll_canvas = tk.Canvas(scroll_container, bg=self.main_window.THEME_BG, highlightthickness=0)
        scroll_frame = tk.Frame(scroll_canvas, bg=self.main_window.THEME_BG)

        vsb = ttk.Scrollbar(scroll_container, orient="vertical", command=scroll_canvas.yview, style="Dark.Vertical.TScrollbar")
        scroll_canvas.configure(yscrollcommand=vsb.set)

        vsb.pack(side="right", fill="y")
        scroll_canvas.pack(side="left", fill="both", expand=True)

        scroll_canvas.create_window((0, 0), window=scroll_frame, anchor="nw")
        scroll_frame.bind("<Configure>", lambda e: scroll_canvas.configure(scrollregion=scroll_canvas.bbox("all")))

        # Hover-to-scroll
        def _on_mousewheel(event):
            scroll_canvas.yview_scroll(int(-1 * (event.delta / 120)), "units")
        scroll_canvas.bind("<Enter>", lambda e: scroll_canvas.bind_all("<MouseWheel>", _on_mousewheel))
        scroll_canvas.bind("<Leave>", lambda e: scroll_canvas.unbind_all("<MouseWheel>"))

        # Vars for checkboxes and weights
        check_vars, weight_vars = {}, {}

        # Store for extract_temp_data()
        self._current_pb_id = pb_id
        self._current_name_var = name_var
        self._current_check_vars = check_vars
        self._current_weight_vars = weight_vars

        # Function to add a section of selectable items
        def add_section(label, df, is_task=False):
            self.themed.create_label(scroll_frame, text=label, font=("Helvetica", 12)).pack(anchor="w", padx=10, pady=(10, 2))

            if is_task:
                def add_new_task():
                    self.main_window.app.widgets.task_editor.create_new()
                    # create_new_task(
                    #     main_window=self.main_window,
                    #     model=self.model,
                    #     popup_stack=self.popup_stack,
                    #     popup_func=self.main_window.app.widgets.task_editor.open,  # use global widgets container
                    #     driven=False
                    # )
                ttk.Button(scroll_frame, text="+ New Task", command=add_new_task, style="Flat.TButton").pack(anchor="e", padx=10, pady=(0, 5))

            for _, r in df.iterrows():
                sid = int(r["ID"])
                if sid == pb_id:
                    continue
                rowf = self.themed.create_frame(scroll_frame)
                rowf.pack(fill="x", padx=10, pady=2)

                initial_checked = sid in weight_map and weight_map[sid] > 0
                initial_weight = weight_map.get(sid, 1 if initial_checked else 0)
                var = tk.BooleanVar(value=initial_checked)
                weight = tk.StringVar(value=str(initial_weight))
                check_vars[sid] = var
                weight_vars[sid] = weight

                tk.Entry(rowf, textvariable=weight, width=5).pack(side="left")

                cb = tk.Checkbutton(
                    rowf,
                    text=r["Name"],
                    variable=var,
                    bg=self.main_window.THEME_BG,
                    fg=self.main_window.TEXT_COLOR,
                    activebackground=self.main_window.THEME_BG,
                    selectcolor=self.main_window.THEME_BG,
                    command=lambda sid=sid: weight.set("1" if check_vars[sid].get() else "0")
                )
                cb.pack(side="left")

        # Populate both sections
        unarchived_pbs = self.model.get_progress_bars(archived=False)
        add_section("Progress Bars", unarchived_pbs, is_task=False)
        unarchived_tasks = self.model.get_tasks(archived=False)
        add_section("Tasks", unarchived_tasks, is_task=True)

        # Save & Cancel buttons
        def save_and_close():
            items = []
            for sid in check_vars:
                if check_vars[sid].get():
                    try:
                        w = int(weight_vars[sid].get())
                        if w > 0:
                            items.append(f"{sid}:{w}")
                    except:
                        continue

            save_data = {
                "Name": name_var.get().strip() or f"Progress {pb_id}",
                "SubItems": ";".join(items),
                "Type": "ProgressBar"
            }

            if self.popup_stack:
                self.popup_stack.save_temp_data(pb_id, save_data)
                if is_new:
                    self.model.add_progress_bar_from_popup(pb_id, save_data)
                else:
                    self.model.update_progress_bar_subitems(pb_id, save_data["Name"], save_data["SubItems"])
                self.popup_stack.pop_and_save()
            else:
                self.model.update_progress_bar_subitems(pb_id, save_data["Name"], save_data["SubItems"])
                top.destroy()
                self.main_window.show_progress()

        def cancel_and_close():
            if self.popup_stack:
                # If this is a brand new item and we're canceling from its own editor, remove it entirely
                if is_new and pb_id in self.popup_stack.temp_data:
                    self.popup_stack.temp_data.pop(pb_id, None)
                self.popup_stack.pop_and_cancel()
            else:
                top.destroy()


        btn_frame = self.themed.create_frame(top)
        btn_frame.pack(pady=10)
        ttk.Button(btn_frame, text="Save", command=save_and_close, style="Flat.TButton").pack(side="left", padx=10)
        ttk.Button(btn_frame, text="Cancel", command=cancel_and_close, style="Flat.TButton").pack(side="left")
