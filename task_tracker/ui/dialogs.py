import tkinter as tk
from tkinter import ttk
import pandas as pd


class ArchiveView:
    """
    Handles the archive view functionality.
    """
    
    def __init__(self, main_window, model, task_widgets, progress_widgets):
        self.main_window = main_window
        self.model = model
        self.task_widgets = task_widgets
        self.progress_widgets = progress_widgets
    
    def show_archive(self):
        """Show archived items with consistent styling."""
        self.main_window.clear_content()
        archived = self.model.df[self.model.df["Archived"]]

        pb_df = archived[archived["Type"] == "ProgressBar"].sort_values(by="Rank")
        task_df = archived[archived["Type"] == "Task"].sort_values(by="Rank")

        # === Progress Bars Section ===
        if not pb_df.empty:
            pb_header_frame = self.main_window.ThemedFrame(self.main_window.content_frame)
            pb_header_frame.pack(fill="x", padx=10, pady=(15, 5))
            self.main_window.ThemedLabel(pb_header_frame, text="Archived Progress Bars", 
                                        font=("Segoe UI", 14, "bold")).pack(anchor="w")
            
            for _, row in pb_df.iterrows():
                self.render_archived_progress_bar(row["ID"])

        # === Tasks Section ===
        if not task_df.empty:
            task_header_frame = self.main_window.ThemedFrame(self.main_window.content_frame)
            task_header_frame.pack(fill="x", padx=10, pady=(20, 5))
            self.main_window.ThemedLabel(task_header_frame, text="Archived Tasks", 
                                        font=("Segoe UI", 14, "bold")).pack(anchor="w")
            
            for _, row in task_df.iterrows():
                self.render_archived_task(row)

        # Show message if no archived items
        if pb_df.empty and task_df.empty:
            empty_frame = self.main_window.ThemedFrame(self.main_window.content_frame)
            empty_frame.pack(fill="both", expand=True)
            
            center_frame = self.main_window.ThemedFrame(empty_frame)
            center_frame.pack(expand=True)
            
            self.main_window.ThemedLabel(center_frame, text="No archived items", 
                                        font=("Segoe UI", 16), fg="#888888").pack(pady=50)

    def render_archived_progress_bar(self, pb_id):
        """Render an archived progress bar using the existing progress bar design."""
        # Use the existing progress bar rendering but mark as archived
        self.progress_widgets.render_pb_row(pb_id, archived=True)

    def render_archived_task(self, row):
        """Render an archived task with consistent styling."""
        tid = row["ID"]
        name = row["Name"]
        status = row["Evaluated Complete"]
        driven = row["Driven"]

        # === Outer row frame ===
        row_frame = self.main_window.ThemedFrame(self.main_window.content_frame)
        row_frame.pack(fill="x", pady=5, padx=10)

        # === Main container ===
        task_frame = self.main_window.ThemedFrame(row_frame)
        task_frame.pack(side="left", fill="x", expand=True)

        # === Content row ===
        content_row = self.main_window.ThemedFrame(task_frame)
        content_row.pack(fill="x")

        # ID label
        id_label = self.main_window.ThemedLabel(content_row, text=f"{tid}", width=6, anchor="w",
                                            font=("Segoe UI", 12))
        id_label.pack(side="left", padx=(0, 10))

        # Archive indicator
        archive_icon = self.main_window.ThemedLabel(content_row, text="📦", font=("Segoe UI", 12))
        archive_icon.pack(side="left", padx=(0, 8))

        # Task info with status
        if driven:
            status_icon = "✅" if status else "❌"
            task_label = self.main_window.ThemedLabel(content_row, 
                                                    text=f"{status_icon} {name} (auto, archived)",
                                                    font=("Segoe UI", 12), fg="#888888")
        else:
            complete_icon = "✅" if row["Complete"] else "❌"
            task_label = self.main_window.ThemedLabel(content_row, 
                                                    text=f"{complete_icon} {name} (manual, archived)",
                                                    font=("Segoe UI", 12), fg="#888888")
        task_label.pack(side="left")

        # Add spacer
        spacer = self.main_window.ThemedFrame(content_row, width=50)
        spacer.pack(side="left")

        # === Right-side buttons ===
        buttons_frame = self.main_window.ThemedFrame(content_row)
        buttons_frame.pack(side="right", padx=(20, 0), anchor="e")

        # Edit button
        ttk.Button(buttons_frame, text="Edit",
                command=lambda: self.task_widgets.edit_task_dialog(tid),
                style="Sleek.TButton").pack(side="left", padx=5)

        # Dependencies button (for tasks)
        ttk.Button(buttons_frame, text="Dependencies",
                command=lambda: self.task_widgets.show_task_dependencies_dialog(tid),
                style="Sleek.TButton").pack(side="left", padx=5)

        # Unarchive button
        ttk.Button(buttons_frame, text="Unarchive",
                command=lambda: self.task_widgets.handle_unarchive_item(tid, self.main_window.refresh_current_view),
                style="Sleek.TButton").pack(side="left", padx=5)

        # Delete button
        ttk.Button(buttons_frame, text="Delete",
                command=lambda: self.task_widgets.handle_delete_item_permanently(tid, self.main_window.refresh_current_view),
                style="Sleek.TButton").pack(side="left", padx=5)


class SharedDialogs:
    """
    Contains shared dialog functionality that might be used across different components.
    """
    
    def __init__(self, main_window):
        self.main_window = main_window
    
    def show_info_dialog(self, title, message):
        """Show a simple information dialog."""
        top = tk.Toplevel(self.main_window.root)
        top.title(title)
        top.geometry("400x200")
        top.configure(bg=self.main_window.THEME_BG)
        
        self.main_window.ThemedLabel(top, text=message, font=("Helvetica", 12)).pack(pady=20, padx=20)
        
        ttk.Button(top, text="OK", command=top.destroy, style="Flat.TButton").pack(pady=10)
    
    def show_confirm_dialog(self, title, message, callback):
        """Show a confirmation dialog with Yes/No buttons."""
        top = tk.Toplevel(self.main_window.root)
        top.title(title)
        top.geometry("400x150")
        top.configure(bg=self.main_window.THEME_BG)
        
        self.main_window.ThemedLabel(top, text=message, font=("Helvetica", 12)).pack(pady=20, padx=20)
        
        btn_frame = self.main_window.ThemedFrame(top)
        btn_frame.pack(pady=10)
        
        def on_yes():
            top.destroy()
            callback(True)
        
        def on_no():
            top.destroy()
            callback(False)
        
        ttk.Button(btn_frame, text="Yes", command=on_yes, style="Flat.TButton").pack(side="left", padx=10)
        ttk.Button(btn_frame, text="No", command=on_no, style="Flat.TButton").pack(side="left", padx=10)