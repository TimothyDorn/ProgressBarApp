import tkinter as tk
from tkinter import ttk
import threading
import time
import platform

try:
    from ..shared import ThemedComponents
except ImportError:
    from shared import ThemedComponents

# Add these new imports for screenshot functionality
try:
    from PIL import Image, ImageTk, ImageGrab
    SCREENSHOT_AVAILABLE = True
except ImportError:
    SCREENSHOT_AVAILABLE = False
    print("PIL not available - screenshot refresh disabled")
print(f"[STARTUP] PIL Import Status: SCREENSHOT_AVAILABLE = {SCREENSHOT_AVAILABLE}")
if SCREENSHOT_AVAILABLE:
    print("[STARTUP] PIL modules loaded successfully")
    try:
        test_image = ImageGrab.grab(bbox=(0, 0, 100, 100))
        print(f"[STARTUP] PIL screenshot test successful: {test_image}")
    except Exception as e:
        print(f"[STARTUP] PIL screenshot test failed: {e}")
else:
    print("[STARTUP] PIL not available - install with: pip install Pillow")

# Set DPI awareness to prevent scaling issues
if platform.system() == "Windows":
    try:
        from ctypes import windll
        windll.user32.SetProcessDPIAware()
        print("[STARTUP] DPI awareness set successfully.")
    except Exception as e:
        print(f"[STARTUP] Failed to set DPI awareness: {e}")


class MainWindow:
    """
    Main application window with navigation and scrollable content area.
    Fixed scrolling and startup issues.
    """
    
    def __init__(self, model):
        self.model = model
        self.current_view = {"mode": "progress"}
        self.expanded_pbs = set()
        
        self.setup_window()
        self.setup_styles()
        self.setup_layout()
        self.setup_navigation()
        self.start_autosave()
        self.current_filter = ""
        
        # Initialize shared theming components
        self.themed = ThemedComponents(self)
        
        # Flag to track if navigation handlers are ready
        self._navigation_ready = False
    
    def setup_window(self):
        """Initialize the main window."""
        self.root = tk.Tk()
        self.root.title("Project Tracker")
        self.root.geometry("1400x700")
        self.root.configure(bg=self.THEME_BG)
        
        # Set global style defaults
        self.root.option_add("*Label.Background", self.THEME_BG)
        self.root.option_add("*Label.Foreground", self.TEXT_COLOR)
        self.root.option_add("*Frame.Background", self.THEME_BG)
    
    @property
    def THEME_BG(self):
        return "#1e1e1e"
    
    @property  
    def TEXT_COLOR(self):
        return "#f0f0f0"
    
    def setup_styles(self):
        """Configure ttk styles for consistent theming."""
        self.style = ttk.Style()
        self.style.theme_use("default")

        # Progress Bar Style
        self.style.configure("Green.Horizontal.TProgressbar",
            thickness=24,
            troughcolor="#2a2a2a",
            background="#4CAF50",  # Flat green fill
            bordercolor="#2a2a2a",
            lightcolor="#4CAF50",
            darkcolor="#4CAF50"
        )

        # Flat Button Style (Dark UI)
        self.style.layout("Flat.TButton",
            [('Button.border', {'children': [('Button.padding',
            {'children': [('Button.label', {'sticky': 'nswe'})], 'sticky': 'nswe'})], 'sticky': 'nswe'})])
        self.style.configure("Flat.TButton",
            background="#2e2e2e",
            foreground=self.TEXT_COLOR,
            borderwidth=1,
            relief="flat",
            padding=6,
            font=("Helvetica", 10))
        self.style.map("Flat.TButton",
            background=[("active", "#444444"), ("pressed", "#333333")])

        # Navigation Button Style
        self.style.configure("Nav.TButton",
            background="#333333",
            foreground=self.TEXT_COLOR,
            borderwidth=0,
            relief="flat",
            padding=6,
            font=("Helvetica", 10))
        self.style.map("Nav.TButton",
            background=[("active", "#555555"), ("pressed", "#444444")],
            foreground=[("disabled", "#aaaaaa")])
        
        # Minimal triangle button (for expand/collapse)
        self.style.configure("Minimal.TButton",
            background="#2a2a2a",
            foreground="#f0f0f0",
            borderwidth=0,
            padding=2,
            font=("Segoe UI", 10)
        )
        self.style.map("Minimal.TButton",
            background=[("active", "#444444")],
            foreground=[("disabled", "#888888")]
        )

        # Sleek text-style button
        self.style.configure("Sleek.TButton",
            background=self.THEME_BG,
            foreground="#f0f0f0",
            borderwidth=1,
            relief="flat",
            padding=6,
            font=("Segoe UI", 10)
        )
        self.style.map("Sleek.TButton",
            background=[("active", "#2e2e2e")],
            bordercolor=[("active", "#888888")],
            foreground=[("disabled", "#888888")]
        )

        # Style for up/down arrows
        self.style.configure("Arrow.TButton",
            font=("Segoe UI", 8),
            background=self.THEME_BG,
            foreground="#f0f0f0",
            borderwidth=1,
            relief="flat",
            padding=2
        )
        self.style.map("Arrow.TButton",
            background=[("active", "#2e2e2e")],
            foreground=[("disabled", "#888888")]
        )

        # Dark Scrollbar Styles
        self.style.configure("Dark.Vertical.TScrollbar",
            background="#333333",        # Main scrollbar background
            troughcolor="#1e1e1e",      # Track background (matches window)
            bordercolor="#333333",       # Border color
            arrowcolor="#f0f0f0",       # Arrow color (light)
            darkcolor="#333333",         # Dark shadow
            lightcolor="#444444")        # Light highlight
        
        self.style.map("Dark.Vertical.TScrollbar",
            background=[("active", "#444444"), ("pressed", "#555555")])

        self.style.configure("Dark.Horizontal.TScrollbar",
            background="#333333",
            troughcolor="#1e1e1e",
            bordercolor="#333333", 
            arrowcolor="#f0f0f0",
            darkcolor="#333333",
            lightcolor="#444444")
        
        self.style.map("Dark.Horizontal.TScrollbar",
            background=[("active", "#444444"), ("pressed", "#555555")])
    

    def setup_layout(self):
        """Create the main layout with navigation and scrollable content."""
        self.nav_frame = tk.Frame(self.root, bg="#333333", highlightthickness=1, highlightbackground="#444444")
        self.nav_frame.pack(fill="x")

        self.outer_frame = tk.Frame(self.root, bg=self.THEME_BG)
        self.outer_frame.pack(fill="both", expand=True, padx=20, pady=20)

        self.scroll_container = tk.Frame(self.outer_frame, bg=self.THEME_BG)
        self.scroll_container.pack(fill="both", expand=True)

        self.scroll_canvas_frame = tk.Frame(self.scroll_container, bg=self.THEME_BG)
        self.scroll_canvas_frame.pack(side="top", fill="both", expand=True)

        self.canvas = tk.Canvas(self.scroll_canvas_frame, bg=self.THEME_BG, highlightthickness=0)
        self.canvas.pack(side="left", fill="both", expand=True)

        self.v_scrollbar = ttk.Scrollbar(self.scroll_canvas_frame, orient="vertical", 
                                    command=self.canvas.yview, style="Dark.Vertical.TScrollbar")
        self.v_scrollbar.pack(side="right", fill="y")
        self.canvas.configure(yscrollcommand=self.v_scrollbar.set)

        self.h_scrollbar = ttk.Scrollbar(self.scroll_container, orient="horizontal", 
                                        command=self.canvas.xview, style="Dark.Horizontal.TScrollbar")
        self.h_scrollbar.pack(side="bottom", fill="x")
        self.canvas.configure(xscrollcommand=self.h_scrollbar.set)

        self.content_frame = tk.Frame(self.canvas, bg=self.THEME_BG)
        self.scroll_window_id = self.canvas.create_window((0, 0), window=self.content_frame, anchor="nw")

        self.content_frame.bind("<Configure>", self.on_frame_configure)
        self.setup_mouse_scroll()
    
    def on_frame_configure(self, event):
        """Update scroll region when content changes."""
        self.canvas.configure(scrollregion=self.canvas.bbox("all"))
        self.canvas.itemconfig(self.scroll_window_id, width=self.canvas.winfo_width())

    def setup_mouse_scroll(self):
        """
        Set up mouse wheel scrolling with popup support using separate event handlers.
        This approach avoids interference between popup and main window scrolling.
        """
        def _main_canvas_scroll(event):
            """Handle scrolling for the main canvas only."""
            try:
                mouse_x = event.x_root
                mouse_y = event.y_root
                
                # Get main canvas coordinates
                canvas_x = self.canvas.winfo_rootx()
                canvas_y = self.canvas.winfo_rooty()
                canvas_width = self.canvas.winfo_width()
                canvas_height = self.canvas.winfo_height()
                
                # Only scroll if mouse is over main canvas AND no popup canvas is under mouse
                if (canvas_x <= mouse_x <= canvas_x + canvas_width and 
                    canvas_y <= mouse_y <= canvas_y + canvas_height):
                    
                    # Quick check: is mouse over any popup canvas?
                    over_popup_canvas = False
                    for toplevel in self.root.winfo_children():
                        if isinstance(toplevel, tk.Toplevel) and toplevel.winfo_viewable():
                            popup_canvas = self._find_canvas_in_widget(toplevel)
                            if popup_canvas and popup_canvas.winfo_viewable():
                                try:
                                    pc_x = popup_canvas.winfo_rootx()
                                    pc_y = popup_canvas.winfo_rooty()
                                    pc_w = popup_canvas.winfo_width()
                                    pc_h = popup_canvas.winfo_height()
                                    
                                    if (pc_x <= mouse_x <= pc_x + pc_w and 
                                        pc_y <= mouse_y <= pc_y + pc_h):
                                        over_popup_canvas = True
                                        break
                                except:
                                    continue
                    
                    # Only scroll main canvas if not over popup canvas
                    if not over_popup_canvas:
                        self.canvas.yview_scroll(int(-1 * (event.delta / 120)), "units")
                        
            except Exception as e:
                # Fallback: just scroll the main canvas
                try:
                    self.canvas.yview_scroll(int(-1 * (event.delta / 120)), "units")
                except:
                    pass

        def _main_canvas_scroll_horizontal(event):
            """Handle horizontal scrolling for the main canvas only."""
            try:
                mouse_x = event.x_root
                mouse_y = event.y_root
                
                canvas_x = self.canvas.winfo_rootx()
                canvas_y = self.canvas.winfo_rooty()
                canvas_width = self.canvas.winfo_width()
                canvas_height = self.canvas.winfo_height()
                
                if (canvas_x <= mouse_x <= canvas_x + canvas_width and 
                    canvas_y <= mouse_y <= canvas_y + canvas_height):
                    
                    over_popup_canvas = False
                    for toplevel in self.root.winfo_children():
                        if isinstance(toplevel, tk.Toplevel) and toplevel.winfo_viewable():
                            popup_canvas = self._find_canvas_in_widget(toplevel)
                            if popup_canvas and popup_canvas.winfo_viewable():
                                try:
                                    pc_x = popup_canvas.winfo_rootx()
                                    pc_y = popup_canvas.winfo_rooty()
                                    pc_w = popup_canvas.winfo_width()
                                    pc_h = popup_canvas.winfo_height()
                                    
                                    if (pc_x <= mouse_x <= pc_x + pc_w and 
                                        pc_y <= mouse_y <= pc_y + pc_h):
                                        over_popup_canvas = True
                                        break
                                except:
                                    continue
                    
                    if not over_popup_canvas:
                        self.canvas.xview_scroll(int(-1 * (event.delta / 120)), "units")
                        
            except Exception as e:
                try:
                    self.canvas.xview_scroll(int(-1 * (event.delta / 120)), "units")
                except:
                    pass

        # Bind to root window
        self.root.bind_all("<MouseWheel>", _main_canvas_scroll)
        self.root.bind_all("<Shift-MouseWheel>", _main_canvas_scroll_horizontal)
    
    def setup_popup_scrolling(self, popup_window):
        """
        Call this method when creating popups to set up their individual scrolling.
        This keeps popup scrolling separate from main window scrolling.
        """
        def _popup_scroll(event):
            """Handle scrolling within a specific popup."""
            try:
                canvas = self._find_canvas_in_widget(popup_window)
                if canvas and canvas.winfo_viewable():
                    mouse_x = event.x_root
                    mouse_y = event.y_root
                    
                    canvas_x = canvas.winfo_rootx()
                    canvas_y = canvas.winfo_rooty()
                    canvas_width = canvas.winfo_width()
                    canvas_height = canvas.winfo_height()
                    
                    if (canvas_x <= mouse_x <= canvas_x + canvas_width and 
                        canvas_y <= mouse_y <= canvas_y + canvas_height):
                        canvas.yview_scroll(int(-1 * (event.delta / 120)), "units")
            except:
                pass
        
        def _popup_scroll_horizontal(event):
            """Handle horizontal scrolling within a specific popup."""
            try:
                canvas = self._find_canvas_in_widget(popup_window)
                if canvas and canvas.winfo_viewable():
                    mouse_x = event.x_root
                    mouse_y = event.y_root
                    
                    canvas_x = canvas.winfo_rootx()
                    canvas_y = canvas.winfo_rooty()
                    canvas_width = canvas.winfo_width()
                    canvas_height = canvas.winfo_height()
                    
                    if (canvas_x <= mouse_x <= canvas_x + canvas_width and 
                        canvas_y <= mouse_y <= canvas_y + canvas_height):
                        canvas.xview_scroll(int(-1 * (event.delta / 120)), "units")
            except:
                pass
        
        # Bind popup-specific scrolling
        popup_window.bind_all("<MouseWheel>", _popup_scroll, add="+")
        popup_window.bind_all("<Shift-MouseWheel>", _popup_scroll_horizontal, add="+")
    
    def _find_canvas_in_widget(self, widget):
        """
        Recursively search for a Canvas widget within the given widget.
        Used to detect if a popup has scrollable content.
        """
        if isinstance(widget, tk.Canvas):
            return widget
        
        try:
            for child in widget.winfo_children():
                result = self._find_canvas_in_widget(child)
                if result:
                    return result
        except:
            pass
        
        return None

    def setup_navigation(self):
        """Create navigation buttons."""
        # Use lambda functions to ensure methods are called at click time, not creation time
        ttk.Button(self.nav_frame, text="Progress Bars", 
                  command=lambda: self.show_progress(), 
                  cursor="hand2", style="Nav.TButton").pack(side="left", padx=10)
        ttk.Button(self.nav_frame, text="Tasks", 
                  command=lambda: self.show_tasks(), 
                  cursor="hand2", style="Nav.TButton").pack(side="left", padx=10)
        ttk.Button(self.nav_frame, text="Archive", 
                  command=lambda: self.show_archive(), 
                  cursor="hand2", style="Nav.TButton").pack(side="left", padx=10)
        ttk.Button(self.nav_frame, text="💾 Save", 
                  command=lambda: self.save_data(), 
                  cursor="hand2", style="Nav.TButton").pack(side="left", padx=10)
        # Spacer
        tk.Frame(self.nav_frame, bg=self.THEME_BG, width=20).pack(side="left")

        # Search box
        self.search_var = tk.StringVar()
        search_entry = tk.Entry(self.nav_frame, textvariable=self.search_var,
                                bg="#2a2a2a", fg=self.TEXT_COLOR, insertbackground=self.TEXT_COLOR,
                                relief="flat", width=32)
        search_entry.pack(side="left", padx=8, ipady=3)
        search_entry.bind("<Return>", lambda e: self.apply_search_filter())
        ttk.Button(self.nav_frame, text="Search", command=self.apply_search_filter, style="Nav.TButton").pack(side="left", padx=(6, 10))
    
    def start_autosave(self):
        """Start the autosave background thread."""
        def autosave_loop():
            while True:
                time.sleep(600)  # every 10 minutes
                if not self.model.is_saved():
                    print("[INFO] Autosaving changes...")
                    self.model.save_data()

        threading.Thread(target=autosave_loop, daemon=True).start()

    def apply_search_filter(self):
        query = (self.search_var.get() or "").strip().lower()
        self.current_filter = query
        self.refresh_current_view()

    
    # === Utility Methods (now using shared theming) ===
    
    def ThemedFrame(self, *args, **kwargs):
        """Create a frame with consistent theming."""
        return self.themed.create_frame(*args, **kwargs)

    def ThemedLabel(self, *args, **kwargs):
        """Create a label with consistent theming."""
        return self.themed.create_label(*args, **kwargs)
    
    def clear_content(self):
        """Remove all widgets from the content frame while preserving scroll position."""
        # Only clear if we're switching views - retained mode handles updates
        for widget in self.content_frame.winfo_children():
            widget.destroy()
    
    def smart_clear_content(self):
        """Clear content only when switching views, not for updates."""
        # This method is used when we actually want to clear everything
        for widget in self.content_frame.winfo_children():
            widget.destroy()
    
    def smooth_refresh(self):
        """Refresh with screenshot overlay - delegates to screenshot_refresh."""
        self.screenshot_refresh()
    
    def _restore_scroll(self, ratio):
        """Helper to restore scroll position."""
        try:
            self.canvas.yview_moveto(ratio)
        except:
            pass

    def screenshot_refresh(self):
        """Refresh with screenshot overlay to eliminate flicker."""
        print(f"[DEBUG] screenshot_refresh started, SCREENSHOT_AVAILABLE = {SCREENSHOT_AVAILABLE}")
        
        if not SCREENSHOT_AVAILABLE:
            print("[DEBUG] PIL not available, using normal refresh")
            self.normal_refresh_with_scroll()
            return
            
        try:
            print("[DEBUG] Taking screenshot...")
            # Preserve scroll position
            try:
                bbox = self.canvas.bbox("all")
                if bbox and bbox[3] > 0:
                    scroll_pos = self.canvas.canvasy(0)
                    scroll_ratio = scroll_pos / bbox[3]
                else:
                    scroll_ratio = 0
            except:
                scroll_ratio = 0
            
            # Take screenshot of current content BEFORE doing anything
            screenshot_image = self.capture_content_screenshot()
            print(f"[DEBUG] Screenshot captured: {screenshot_image is not None}")
            
            if screenshot_image:
                print("[DEBUG] Creating overlay BEFORE clearing content...")
                # Create overlay FIRST, while content is still visible
                overlay = self.create_screenshot_overlay(screenshot_image)
                print(f"[DEBUG] Overlay created: {overlay is not None}")
                
                if overlay:
                    # Force the overlay to be on top
                    overlay.tkraise()
                    print("[DEBUG] Overlay raised to front")
                    
                    # Small delay to ensure overlay is fully rendered
                    def do_refresh():
                        print("[DEBUG] Clearing content behind overlay...")
                        # NOW clear content (hidden behind overlay)
                        self.clear_content()
                        
                        print("[DEBUG] Rendering new content...")
                        # Render new content (still hidden behind overlay)
                        self.render_current_view()
                        
                        # Remove overlay after content is rendered and restore scroll
                        def cleanup():
                            print("[DEBUG] Cleanup called - removing overlay")
                            self.remove_overlay(overlay)
                            if scroll_ratio > 0:
                                self._restore_scroll(scroll_ratio)
                            print("[DEBUG] Cleanup completed")
                        
                        print("[DEBUG] Scheduling cleanup in 75ms")
                        self.root.after(100, cleanup)
                    
                    # Delay the actual refresh just slightly to ensure overlay is visible
                    self.root.after(10, do_refresh)
                else:
                    print("[DEBUG] Overlay creation failed")
                    self.clear_content()
                    self.render_current_view()
                    if scroll_ratio > 0:
                        self._restore_scroll(scroll_ratio)
            else:
                print("[DEBUG] Screenshot failed, using normal refresh")
                self.normal_refresh_with_scroll()
                
        except Exception as e:
            print(f"[DEBUG] Exception in screenshot_refresh: {e}")
            import traceback
            traceback.print_exc()
            self.normal_refresh_with_scroll()
    
    def capture_content_screenshot(self):
        """Capture the visible content area (outer_frame) to reduce flicker."""
        self.root.update_idletasks()

        x = self.root.winfo_rootx()
        y = self.root.winfo_rooty()
        width = self.root.winfo_width()
        height = self.root.winfo_height()

        print(f"[DEBUG] Screenshot coords: x={x}, y={y}, width={width}, height={height}")

        try:
            screenshot = ImageGrab.grab(bbox=(x, y, x + width, y + height), all_screens=True)
            if screenshot:
                print("[DEBUG] Screenshot captured: True")
                self.screenshot_image = ImageTk.PhotoImage(screenshot)

                self.screenshot_overlay = tk.Toplevel(self.root)
                self.screenshot_overlay.overrideredirect(True)
                self.screenshot_overlay.geometry(f"{width}x{height}+{x}+{y}")
                self.screenshot_overlay.lift()
                self.screenshot_overlay.attributes("-topmost", True)

                label = tk.Label(self.screenshot_overlay, image=self.screenshot_image, borderwidth=0, bg=self.THEME_BG)
                label.pack()

                self.root.after(150, self.hide_screenshot_overlay)
                return self.screenshot_image
            else:
                print("[DEBUG] Screenshot failed: ImageGrab.grab returned None")
                return None
        except Exception as e:
            print(f"[ERROR] Screenshot exception: {e}")
            return None

    
    # Replace your create_screenshot_overlay method with this full-window approach:
    def create_screenshot_overlay(self, screenshot_image):
        """Create an overlay that covers the entire main window."""
        try:
            # Get the ENTIRE main window coordinates
            main_x = self.root.winfo_rootx()
            main_y = self.root.winfo_rooty()
            main_width = self.root.winfo_width()
            main_height = self.root.winfo_height()
            
            # Create a toplevel window that covers the ENTIRE main window
            overlay_window = tk.Toplevel(self.root)
            overlay_window.overrideredirect(True)  # Remove window decorations
            overlay_window.wm_attributes("-topmost", True)  # Always on top
            overlay_window.configure(bg=self.THEME_BG)  # Dark background
            
            # Position it immediately (no delay)
            overlay_window.geometry(f"{main_width}x{main_height}+{main_x}+{main_y}")
                        
            # Convert PIL image to PhotoImage (use the existing one from capture)
            photo = screenshot_image
            
            # Create the screenshot image immediately
            overlay_label = tk.Label(overlay_window, image=photo, 
                                    bg=self.THEME_BG, borderwidth=0, highlightthickness=0)
            overlay_label.image = photo  # Keep reference
            overlay_label.place(x=0, y=0)
            
            # Force immediate update
            overlay_window.update_idletasks()
            overlay_window.lift()
            
            print(f"[DEBUG] Instant overlay created at ({main_x}, {main_y}) size {main_width}x{main_height}")
            
            # Return wrapper object
            class ToplevelOverlay:
                def __init__(self, window, label, photo_ref):
                    self.window = window
                    self.label = label
                    self.photo_ref = photo_ref
                
                def winfo_exists(self):
                    try:
                        return self.window.winfo_exists()
                    except:
                        return False
                
                def destroy(self):
                    try:
                        self.window.destroy()
                        print(f"[DEBUG] Instant overlay destroyed")
                    except Exception as e:
                        print(f"[DEBUG] Error destroying overlay: {e}")
                
                def tkraise(self):
                    try:
                        self.window.lift()
                        self.window.wm_attributes("-topmost", True)
                        print(f"[DEBUG] Instant overlay raised to front")
                    except Exception as e:
                        print(f"[DEBUG] Error raising overlay: {e}")
            
            return ToplevelOverlay(overlay_window, overlay_label, photo)
            
        except Exception as e:
            print(f"[DEBUG] Instant overlay creation failed: {e}")
            import traceback
            traceback.print_exc()
            return None
    
    def hide_screenshot_overlay(self):
        """Remove the temporary screenshot overlay if it exists."""
        if hasattr(self, "screenshot_overlay") and self.screenshot_overlay:
            self.screenshot_overlay.destroy()
            self.screenshot_overlay = None
    
    def remove_overlay(self, overlay):
        """Remove the screenshot overlay."""
        try:
            if overlay and overlay.winfo_exists():
                overlay.destroy()
        except Exception as e:
            print(f"Overlay removal failed: {e}")
    
    def normal_refresh_with_scroll(self):
        """Fallback normal refresh method with scroll preservation."""
        # Preserve scroll position
        try:
            bbox = self.canvas.bbox("all")
            if bbox and bbox[3] > 0:
                scroll_pos = self.canvas.canvasy(0)
                scroll_ratio = scroll_pos / bbox[3]
            else:
                scroll_ratio = 0
        except:
            scroll_ratio = 0
        
        # Do normal refresh
        self.clear_content()
        self.render_current_view()
        
        # Restore scroll position
        if scroll_ratio > 0:
            self.root.after_idle(lambda: self._restore_scroll(scroll_ratio))
    
    def render_current_view(self):
        """Render the current view - helper method."""
        if self.current_view["mode"] == "progress":
            self.show_progress()
        elif self.current_view["mode"] == "tasks":
            self.show_tasks()
        elif self.current_view["mode"] == "archive":
            self.show_archive()
    
    def update_and_redraw(self):
        """Refresh derived fields and re-render the current view with smooth scrolling."""
        print("[DEBUG] update_and_redraw called")
        self.model.update_derived_fields()
        print("[DEBUG] About to call screenshot_refresh")
        self.screenshot_refresh()
        print("[DEBUG] screenshot_refresh call completed")
    
    def show_progress(self):
        """Show or refresh the progress bars view."""
        if not self._navigation_ready:
            return
        self.current_page = "ProgressBars"
        self.current_view["mode"] = "progress"
        if hasattr(self, "progress_widgets"):
            self.progress_widgets.show_progress()

    def show_tasks(self):
        """Show or refresh the tasks view."""
        if not self._navigation_ready:
            return
        self.current_page = "Tasks"
        self.current_view["mode"] = "tasks"
        if hasattr(self, "task_widgets"):
            self.task_widgets.show_tasks()

    def show_archive(self):
        """Show or refresh the archive view."""
        if not self._navigation_ready:
            return
        self.current_page = "Archive"
        self.current_view["mode"] = "archive"
        if hasattr(self, "archive_view"):
            self.archive_view.show_archive()


    def refresh_current_view(self):
        """Refresh the current view with screenshot overlay (for same-view updates)."""
        print(f"[DEBUG] refresh_current_view called for mode: {self.current_view['mode']}")
        self.screenshot_refresh()
    
    def setup_navigation_handlers(self, progress_handler, tasks_handler, archive_handler):
        """Set the actual navigation handlers after initialization."""        
        # Set the handlers
        self.show_progress = progress_handler
        self.show_tasks = tasks_handler
        self.show_archive = archive_handler
        self._navigation_ready = True
        
        # Create tracked versions
        original_progress = progress_handler
        original_tasks = tasks_handler
        original_archive = archive_handler
        
        def tracked_progress():
            self.current_view["mode"] = "progress"
            original_progress()
        
        def tracked_tasks():
            self.current_view["mode"] = "tasks" 
            original_tasks()
            
        def tracked_archive():
            self.current_view["mode"] = "archive"
            original_archive()
        
        # Replace with tracked versions
        self.show_progress = tracked_progress
        self.show_tasks = tracked_tasks
        self.show_archive = tracked_archive
        
        # Show brief loading screen, then auto-transition to progress view
        self.show_loading_screen()
    
    def save_data(self):
        """Save the current data."""
        self.model.save_data()
    
    # === Progress Bar Methods ===
    
    def toggle_pb_expand(self, pb_id):
        """Toggle whether a progress bar is expanded to show subtasks/sub-bars."""
        print(f"[DEBUG] toggle_pb_expand called for pb_id {pb_id}")
        if pb_id in self.expanded_pbs:
            self.expanded_pbs.remove(pb_id)
        else:
            self.expanded_pbs.add(pb_id)

        # Use refresh_current_view instead of view switching
        print("[DEBUG] Calling refresh_current_view from toggle_pb_expand")
        self.refresh_current_view()
    
    # === General Item Operations ===
    
    def swap_ranks(self, id1, id2):
        """Swap display order between two items (used by up/down buttons)."""
        print(f"[DEBUG] swap_ranks called for {id1}, {id2}")
        changed = self.model.swap_ranks(id1, id2)
        if changed:
            print("[DEBUG] Ranks changed, calling screenshot_refresh")
            self.screenshot_refresh()
        else:
            print("[DEBUG] No change in ranks, skipping refresh")
    
    def show_loading_screen(self):
        """Show a brief loading screen that auto-transitions to progress view."""
        self.clear_content()
        
        # Create loading screen with app branding
        loading_frame = self.ThemedFrame(self.content_frame)
        loading_frame.pack(expand=True, fill="both")
        
        # Center the loading content
        center_frame = self.ThemedFrame(loading_frame)
        center_frame.pack(expand=True, fill="both")
        center_frame.grid_rowconfigure(0, weight=1)
        center_frame.grid_columnconfigure(0, weight=1)
        
        content_frame = self.ThemedFrame(center_frame)
        content_frame.grid(row=0, column=0)
        
        # App title
        title_label = self.ThemedLabel(content_frame, text="Project Tracker", 
                                     font=("Helvetica", 24, "bold"))
        title_label.pack(pady=(0, 20))
        
        # Loading indicator (you could add a spinner here if desired)
        loading_label = self.ThemedLabel(content_frame, text="Loading workspace...", 
                                       font=("Helvetica", 12), fg="#888888")
        loading_label.pack()
        
        # Auto-transition to progress view after very brief delay
        # Using after() ensures it happens after the UI is fully rendered
        self.root.after(100, self._transition_to_progress)
    
    def _transition_to_progress(self):
        """Internal method to transition from loading screen to progress view."""
        self.show_progress()
    
    def run(self):
        """Start the main event loop."""
        self.root.mainloop()