"""
Shared UI components and dialogs used across the application.
Centralizes theming, common dialogs, and validation patterns.
"""
import tkinter as tk
from tkinter import ttk


class ThemedComponents:
    """
    Provides themed UI components with consistent styling.
    Eliminates duplicate theming code across widget files.
    """
    
    def __init__(self, main_window):
        self.main_window = main_window
    
    def create_frame(self, parent, **kwargs):
        """Create a frame with consistent theming."""
        return tk.Frame(parent, bg=self.main_window.THEME_BG, **kwargs)
    
    def create_label(self, parent, **kwargs):
        """Create a label with consistent theming."""
        if 'fg' not in kwargs and 'foreground' not in kwargs:
            kwargs['fg'] = self.main_window.TEXT_COLOR
        if 'bg' not in kwargs and 'background' not in kwargs:
            kwargs['bg'] = self.main_window.THEME_BG
        return tk.Label(parent, **kwargs)
    
    def create_button_row_frame(self, parent):
        """Create a frame for holding action buttons with consistent spacing."""
        frame = self.create_frame(parent)
        frame.pack(side="right", padx=10)
        return frame
    
    def create_rank_buttons(self, parent, item_id, all_ids, swap_callback):
        """Create up/down arrow buttons for reordering items."""
        rank_frame = self.create_frame(parent)
        rank_frame.pack(side="left", padx=8)  # increased padding for spacing

        if item_id in all_ids:
            idx = all_ids.index(item_id)

            # Up arrow
            if idx > 0:
                above_id = all_ids[idx - 1]
                ttk.Button(rank_frame, text="↑",
                        command=lambda: swap_callback(item_id, above_id),
                        style="Sleek.TButton", width=3).pack(side="left", padx=2)

            # Down arrow
            if idx < len(all_ids) - 1:
                below_id = all_ids[idx + 1]
                ttk.Button(rank_frame, text="↓",
                        command=lambda: swap_callback(item_id, below_id),
                        style="Sleek.TButton", width=3).pack(side="left", padx=2)

        return rank_frame



class ArchiveDialogManager:
    """
    Manages archive/unarchive confirmation dialogs.
    Eliminates duplicate dialog code between task and progress widgets.
    """
    
    def __init__(self, main_window):
        self.main_window = main_window
        self.themed = ThemedComponents(main_window)
    
    def show_archive_choice_dialog(self, title, message):
        """Show a custom dialog with three archive options."""
        top = tk.Toplevel(self.main_window.root)
        top.title(title)
        top.geometry("600x400")
        top.configure(bg=self.main_window.THEME_BG)
        top.grab_set()  # Make it modal
        
        result = {"choice": "cancel"}
        
        # Message
        msg_frame = self.themed.create_frame(top)
        msg_frame.pack(fill="both", expand=True, padx=20, pady=20)
        
        tk.Message(msg_frame, text=message, width=550, font=("Helvetica", 11),
                   bg=self.main_window.THEME_BG, fg=self.main_window.TEXT_COLOR).pack(fill="both", expand=True)
        
        # Buttons
        btn_frame = self.themed.create_frame(top)
        btn_frame.pack(pady=20)
        
        def on_choice(choice):
            result["choice"] = choice
            top.destroy()
        
        ttk.Button(btn_frame, text="Archive Item Only", 
                  command=lambda: on_choice("item_only"),
                  style="Flat.TButton").pack(side="left", padx=10)
        ttk.Button(btn_frame, text="Archive All Nested Items", 
                  command=lambda: on_choice("all_nested"),
                  style="Flat.TButton").pack(side="left", padx=10)
        ttk.Button(btn_frame, text="Cancel", 
                  command=lambda: on_choice("cancel"),
                  style="Flat.TButton").pack(side="left", padx=10)
        
        # Wait for dialog to close
        top.wait_window()
        return result["choice"]
    
    def show_info_dialog(self, title, message):
        """Show a simple information dialog."""
        top = tk.Toplevel(self.main_window.root)
        top.title(title)
        top.geometry("400x200")
        top.configure(bg=self.main_window.THEME_BG)
        
        self.themed.create_label(top, text=message, font=("Helvetica", 12)).pack(pady=20, padx=20)
        
        ttk.Button(top, text="OK", command=top.destroy, style="Flat.TButton").pack(pady=10)
    
    def show_confirm_dialog(self, title, message, callback):
        """Show a confirmation dialog with Yes/No buttons."""
        top = tk.Toplevel(self.main_window.root)
        top.title(title)
        top.geometry("400x150")
        top.configure(bg=self.main_window.THEME_BG)
        
        self.themed.create_label(top, text=message, font=("Helvetica", 12)).pack(pady=20, padx=20)
        
        btn_frame = self.themed.create_frame(top)
        btn_frame.pack(pady=10)
        
        def on_yes():
            top.destroy()
            callback(True)
        
        def on_no():
            top.destroy()
            callback(False)
        
        ttk.Button(btn_frame, text="Yes", command=on_yes, style="Flat.TButton").pack(side="left", padx=10)
        ttk.Button(btn_frame, text="No", command=on_no, style="Flat.TButton").pack(side="left", padx=10)


class ValidationMixin:
    """
    Provides common validation patterns used across the application.
    """
    
    @staticmethod
    def validate_name(name):
        """Validate and clean a name input."""
        cleaned = name.strip()
        return cleaned if cleaned else "Unnamed Item"
    
    @staticmethod
    def validate_weight(weight_str):
        """Validate and convert a weight string to integer."""
        try:
            weight = int(weight_str)
            return max(0, weight)  # Ensure non-negative
        except ValueError:
            return 0
    
    @staticmethod
    def format_child_list(children):
        """Format a list of children for display in dialogs."""
        child_list = []
        for child in children:
            if child.get("weight") is not None:
                child_list.append(f"• {child['name']} (ID {child['id']}) - Weight: {child['weight']}")
            else:
                child_list.append(f"• {child['name']} (ID {child['id']})")
        return "\n".join(child_list)
    

class CustomProgressBar(tk.Canvas):
    def __init__(self, parent, width=800, height=20, bg="#2a2a2a", fg="#4CAF50", border="#1e1e1e", radius=10, percent=0, **kwargs):
        super().__init__(parent, width=width, height=height, bg=bg, highlightthickness=0, bd=0, **kwargs)
        self.bg_color = bg
        self.fg_color = fg
        self.border_color = border
        self.radius = radius
        self.percent = percent
        self.width = width
        self.height = height
        self.draw_bar()

    def draw_bar(self):
        self.delete("all")
        w = self.width
        h = self.height
        r = self.radius
        fill_width = max(0, min(1.0, self.percent / 100)) * w

        # Background border
        self.create_rounded_rect(0, 0, w, h, r, fill=self.border_color)

        # Inner background
        self.create_rounded_rect(2, 2, w - 2, h - 2, r-2, fill=self.bg_color)

        # Gradient fill
        if fill_width > 4:
            full_steps = int(self.width)
            visible_steps = int(fill_width)
            for i in range(visible_steps):
                x1 = 2 + i
                x2 = x1 + 1
                progress_ratio = i / full_steps  # normalized to full bar width
                brightness = 0.4 + 0.6 * progress_ratio  # from 40% to 100%
                color = self.adjust_brightness(self.fg_color, brightness)
                self.create_line(x1, 2, x2, h - 2, fill=color)

        
    def update_percent(self, percent):
        self.percent = percent
        self.draw_bar()

    def create_rounded_rect(self, x1, y1, x2, y2, radius, **kwargs):
        """Draw a rounded rectangle using one call."""
        points = [
            x1+radius, y1,
            x2-radius, y1,
            x2, y1,
            x2, y1+radius,
            x2, y2-radius,
            x2, y2,
            x2-radius, y2,
            x1+radius, y2,
            x1, y2,
            x1, y2-radius,
            x1, y1+radius,
            x1, y1
        ]
        return self.create_polygon(points, smooth=True, splinesteps=20, **kwargs)
    
    @staticmethod
    def adjust_brightness(hex_color, factor):
        """Lighten/darken a hex color by a factor (0.0 to 1.0)."""
        hex_color = hex_color.lstrip("#")
        r = int(hex_color[0:2], 16)
        g = int(hex_color[2:4], 16)
        b = int(hex_color[4:6], 16)
        r = min(255, max(0, int(r * factor)))
        g = min(255, max(0, int(g * factor)))
        b = min(255, max(0, int(b * factor)))
        return f"#{r:02x}{g:02x}{b:02x}"

