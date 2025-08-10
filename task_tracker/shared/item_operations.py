"""
Shared item operations (archive, unarchive, delete) used by both
task widgets and progress widgets. Eliminates duplicate business logic.
"""
from tkinter import messagebox

from .ui_components import ArchiveDialogManager, ValidationMixin


class ItemOperationsMixin:
    """
    Mixin providing common item operations for both task and progress widgets.
    Eliminates duplicate archive/unarchive/delete code.
    """
    
    def __init_operations__(self, main_window, model):
        """Initialize the operations mixin. Call from widget __init__."""
        self.main_window = main_window
        self.model = model
        self.archive_dialog_manager = ArchiveDialogManager(main_window)
        self.validator = ValidationMixin()
    
    def handle_archive_item(self, item_id, refresh_callback):
        """
        Handle archiving an item with enhanced dependency checking.
        refresh_callback: function to call after successful operation
        """
        upstream, direct_children, all_nested_children = self.model.archive_item(item_id)
        
        # Check for upstream dependencies  
        if upstream:
            # Don't warn if the only parent is the item itself
            if len(upstream) == 1 and upstream[0]["ID"] == item_id:
                pass
            else:
                names = "\n".join(f"• {row['Name']} (ID {row['ID']})" for row in upstream)
                choice = messagebox.askyesnocancel("Cannot Archive",
                    f"This item is used by the following items:\n\n{names}\n\nArchiving it may break those dependencies.\n\nDo you still want to archive this item?")
                if choice is None:  # Cancel pressed
                    return
                if choice is False:  # No
                    return
        
        # Check for direct children (show only top-level in warning)
        if direct_children:
            child_names = self.validator.format_child_list(direct_children)
            
            # Create custom dialog with three options
            choice = self.archive_dialog_manager.show_archive_choice_dialog(
                "Archive Dependencies Found",
                f"This item has the following direct dependencies:\n\n{child_names}\n\nWhat would you like to do?"
            )
            
            if choice == "cancel":
                return
            elif choice == "item_only":
                self.model.confirm_archive_item(item_id, archive_children=False)
            elif choice == "all_nested":
                children_ids = [child["id"] for child in all_nested_children]
                self.model.confirm_archive_item(item_id, archive_children=True, children_to_archive=children_ids)
        else:
            # No children, just archive the item
            self.model.confirm_archive_item(item_id, archive_children=False)

        refresh_callback()
    
    def handle_unarchive_item(self, item_id, refresh_callback):
        """
        Handle unarchiving an item with dependency checking.
        refresh_callback: function to call after successful operation
        """
        children = self.model.unarchive_item(item_id)
        
        # Ask to unarchive children
        unarchive_children = False
        if children:
            child_names = "\n".join(f"• {self.model.get_item_by_id(cid)['Name']} (ID {cid})" for cid in children)
            choice = messagebox.askyesnocancel("Also Unarchive Sub-Items?",
                f"This item has the following archived subtasks/sub-bars:\n\n{child_names}\n\nWould you like to unarchive them too?")
            if choice is None:
                return  # Cancel
            unarchive_children = choice

        # Unarchive the main item
        self.model.confirm_unarchive_item(item_id, unarchive_children)
        refresh_callback()
    
    def handle_delete_item_permanently(self, item_id, refresh_callback):
        """
        Handle permanent deletion of an item with confirmation.
        refresh_callback: function to call after successful operation
        """
        def on_confirm(confirmed):
            if confirmed:
                self.model.delete_item_permanently(item_id)
                refresh_callback()
        
        self.archive_dialog_manager.show_confirm_dialog(
            "Confirm Deletion", 
            "Permanently delete this item?",
            on_confirm
        )
    
    def handle_toggle_task_complete(self, task_id, var, refresh_callback):
        """
        Handle toggling task completion status.
        refresh_callback: function to call after successful operation
        """
        changed = self.model.toggle_task_complete(task_id, var.get())
        if changed:  # Only refresh if something actually changed
            refresh_callback()