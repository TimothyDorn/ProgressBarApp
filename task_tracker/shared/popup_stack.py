class PopupStackManager:
    """
    Manages a stack of popup dialogs, enabling nesting and return-to-previous behavior.
    """
    _extractors = {}

    def __init__(self, main_window, model):
        self.main_window = main_window
        self.model = model
        self.stack = []
        self.temp_data = {}
        self.current_popup_window = None

    @classmethod
    def register_extractor(cls, item_type, extractor_func):
        """Register a function to extract temp data for a given type."""
        cls._extractors[item_type] = extractor_func

    def _save_current_popup_data(self):
        if not self.stack:
            return

        context = self.stack[-1]
        item_id = context["item_id"]
        item_type = context["item_type"]

        extractor = self._extractors.get(item_type)
        if callable(extractor):
            data = extractor(item_id)
            if data:
                self.save_temp_data(item_id, data)
    
    def get_underlying_page(self):
        """Return the page we were on before the first popup opened."""
        if self.stack:
            return self.stack[0].get("previous_page")
        return None


    def push(self, item_id, item_type, is_new, popup_func, **kwargs):
        if self.current_popup_window:
            try:
                self._save_current_popup_data()
                self.current_popup_window.destroy()
            except Exception as e:
                print("[WARN] Failed to destroy current popup:", e)

        context = {
            "item_id": item_id,
            "item_type": item_type,
            "is_new": is_new,
            "popup_func": popup_func,
            "kwargs": kwargs,
        }

        # Store the page we were on before the first popup opened
        if not self.stack:
            context["previous_page"] = getattr(self.main_window, "current_page", None)


        self.stack.append(context)
        print(f"[POPUP] Pushed context: {item_id=} is_new={is_new} stack_depth={len(self.stack)}")

        self._show_current_context()


    def pop_and_save(self):
        """
        Close the current popup and return to previous one.
        If this was the last popup, return to the page we started from.
        """
        if self.current_popup_window:
            try:
                self.current_popup_window.destroy()
            except Exception:
                pass
            self.current_popup_window = None

        if self.stack:
            popped = self.stack.pop()
            print(f"[POPUP] Popped context (save): {popped['item_id']}")

            if self.stack:
                # Show the previous popup still in the stack
                self._show_current_context()
            else:
                # ✅ Stack is empty → we just closed the first popup
                print("[POPUP] Stack empty after save")

                # Get the page we started on from the first popup's stored context
                underlying_page = popped.get("previous_page")
                print(f"[POPUP] Returning to underlying page: {underlying_page}")

                # Map page names to their refresh functions
                page_refresh_map = {
                    "ProgressBars": self.main_window.show_progress,
                    "Tasks": self.main_window.show_tasks,
                    "Archive": self.main_window.show_archive,
                    # Add more pages here as needed
                }

                refresh_func = page_refresh_map.get(underlying_page)
                if callable(refresh_func):
                    refresh_func()
        else:
            print("[POPUP] Stack empty after save (no popped context)")


    def pop_and_cancel(self):
        """
        Cancel the current popup (discard temp data) and return to previous.
        """
        if self.current_popup_window:
            try:
                self.current_popup_window.destroy()
            except Exception:
                pass
            self.current_popup_window = None

        if self.stack:
            popped = self.stack.pop()
            print(f"[POPUP] Popped context (cancel): {popped['item_id']}")
            self.temp_data.pop(popped["item_id"], None)

        if self.stack:
            self._show_current_context()
        else:
            print("[POPUP] Stack empty after cancel")

    def _show_current_context(self):
        """
        Reopen the popup at the top of the stack.
        """
        context = self.stack[-1]
        self.current_popup_window = None
        context["popup_func"](context["item_id"], is_new=context["is_new"], **context["kwargs"])

    def save_temp_data(self, item_id, data_dict):
        """
        Save temporary edits for a popup dialog.
        """
        self.temp_data[item_id] = data_dict
        print(f"[POPUP] Saved temp data: {item_id=} keys={list(data_dict.keys())}")

    def get_temp_data(self, item_id):
        """
        Retrieve temporary edits (if any).
        """
        return self.temp_data.get(item_id, None)

