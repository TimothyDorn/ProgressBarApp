import pandas as pd
import re

try:
    from .utils import (
        parse_complete, parse_driven, validate_subitems_expression,
        evaluate_task, compute_progress, normalize_bool_column
    )
except ImportError:
    from utils import (
        parse_complete, parse_driven, validate_subitems_expression,
        evaluate_task, compute_progress, normalize_bool_column
    )


class TaskTrackerModel:
    """
    Handles all data operations and business logic for the task tracker.
    Updated with consistent naming conventions.
    """
    
    def __init__(self, csv_path):
        self.csv_path = csv_path
        self.df = None
        self.saved_flag = {"saved": True}
        self.load_data()
    
    def load_data(self):
        """Load and prepare the CSV data."""
        self.df = pd.read_csv(self.csv_path)
        self.df["ID"] = pd.to_numeric(self.df["ID"], errors="coerce").fillna(-1).astype(int)
        self.df["Rank"] = pd.to_numeric(self.df["Rank"], errors="coerce").fillna(-1).astype(int)
        self.df = self.df[self.df["ID"] >= 0]
        self.df["Complete"] = self.df["Complete"].apply(parse_complete)
        self.df["Driven"] = self.df["Driven"].apply(parse_driven)
        self.df["Archived"] = self.df.get("Archived", False).astype(bool)

        # Call update_derived_fields first to sanitize data
        self.update_derived_fields()
        
        # Validate task expressions - only for driven tasks
        valid_ids = set(self.df[self.df["Type"] == "Task"]["ID"])
        for i, row in self.df.iterrows():
            if row["Type"] == "Task" and row["Driven"]:  # NEW: only validate driven tasks
                expr = str(row.get("SubItems", "")).strip()
                valid, msg = validate_subitems_expression(expr, valid_ids)
                if not valid:
                    print(f"[WARNING] Invalid SubItems for Driven Task {row['Name']} (ID {row['ID']}): {msg}")
        
        
    
    def update_derived_fields(self):
        """
        Recalculate derived columns in the dataframe:
        - For Tasks: compute 'Evaluated Complete' using logical SubItems expression
        - For Progress Bars: compute 'Progress (%)' based on weighted subitems
        """

        # Normalize "Complete" values and build complete_dict keyed by ID
        def normalize_bool(val):
            if isinstance(val, str):
                val = val.strip().lower()
                if val in {"true", "yes", "1"}:
                    return True
                if val in {"false", "no", "0", ""}:
                    return False
            try:
                return bool(int(val)) if not isinstance(val, bool) else val
            except:
                return False  # fallback

        self.df["Complete"] = self.df["Complete"].map(normalize_bool)

        complete_dict = dict(zip(
            self.df[self.df["Type"] == "Task"]["ID"],
            self.df[self.df["Type"] == "Task"]["Complete"].astype(bool)
        ))

        # --- Sanitize invalid driven tasks ---
        for idx, row in self.df[self.df["Type"] == "Task"].iterrows():
            tid = row["ID"]
            subitems = str(row["SubItems"]).strip()
            is_driven = bool(row["Driven"])

            if is_driven:
                if not subitems:
                    self.df.at[idx, "Driven"] = False
                else:
                    ref_ids = set(int(s) for s in re.findall(r'\d+', subitems))
                    if not ref_ids - {tid}:
                        self.df.at[idx, "Driven"] = False

        # === Recursive evaluation cache for driven tasks
        eval_cache = {}

        def eval_task_recursive(task_id):
            # Manual tasks: return manual completion
            row = self.get_item_by_id(task_id)
            if row is None or row["Type"] != "Task":
                return False
            if not row["Driven"]:
                return bool(row["Complete"])
            if task_id in eval_cache:
                return eval_cache[task_id]  # prevent re-evaluation loops

            expr = str(row.get("SubItems", ""))
            try:
                tokens = re.findall(r'\d+|[&|!()]', expr)
                translated_tokens = []
                for token in tokens:
                    if token.isdigit():
                        tid = int(token)
                        translated_tokens.append(str(eval_task_recursive(tid)))
                    elif token == "&":
                        translated_tokens.append(" and ")
                    elif token == "|":
                        translated_tokens.append(" or ")
                    elif token == "!":
                        translated_tokens.append(" not ")
                    elif token in ("(", ")"):
                        translated_tokens.append(token)
                safe_expr = "".join(translated_tokens)
                result = bool(eval(safe_expr))
            except Exception:
                result = False

            eval_cache[task_id] = result
            return result

        # === Apply recursive evaluation
        self.df["Evaluated Complete"] = self.df.apply(
            lambda row: eval_task_recursive(row["ID"]) if row["Type"] == "Task" else None,
            axis=1
        )

        # === Compute progress bars recursively
        self.df["Progress (%)"] = self.df.apply(
            lambda row: compute_progress(row["ID"], self.df, complete_dict, {}) if row["Type"] == "ProgressBar" else None,
            axis=1
        )

        return self.df

    
    def mark_unsaved(self):
        """Mark the data as modified (unsaved)."""
        self.saved_flag["saved"] = False
    
    def save_data(self):
        print("[MODEL] Saving to CSV...")

        # Sanitize critical columns
        for col in ["Complete", "Evaluated Complete", "Archived", "Driven"]:
            if col in self.df.columns:
                self.df[col] = normalize_bool_column(self.df[col])

        for col in ["ID", "Rank"]:
            if col in self.df.columns:
                self.df[col] = pd.to_numeric(self.df[col], errors="coerce").fillna(0).astype(int)

        self.update_derived_fields()
        self.df.to_csv(self.csv_path, index=False)
    
    def is_saved(self):
        """Check if all changes have been saved."""
        return self.saved_flag["saved"]
    
    # === Task Operations ===
    
    def toggle_task_complete(self, task_id, complete):
        """Mark a task manually complete/incomplete and override auto mode."""
        idx = self.df[self.df["ID"] == task_id].index[0]
        current_complete = bool(self.df.at[idx, "Complete"])
        current_driven = bool(self.df.at[idx, "Driven"])
        
        # Only update if something actually changed
        if current_complete != complete or current_driven != False:
            self.df.at[idx, "Complete"] = complete
            self.df.at[idx, "Driven"] = False
            self.update_derived_fields()
            self.mark_unsaved()
            return True  # Signal that refresh is needed
        return False  # No refresh needed
    
    def toggle_task_driven(self, task_id):
        """Toggle whether a task is auto-completed by subtasks or user-controlled."""
        idx = self.df[self.df["ID"] == task_id].index[0]
        row = self.df.loc[idx]
        expr = str(row["SubItems"])
        tokens = re.findall(r'\b\d+\b', expr)
        referenced_ids = {int(t) for t in tokens if int(t) != task_id}
        
        # If only referencing itself, prevent switching to driven
        if not referenced_ids:
            if not self.df.at[idx, "Driven"]:
                return False, "This task only references itself. It must remain under direct user control."
        
        self.df.at[idx, "Driven"] = not self.df.at[idx, "Driven"]
        self.update_derived_fields()
        self.mark_unsaved()
        return True, "Success"
    
    def update_task_subitems(self, task_id, name, subitems_expr, driven):
        """Update a task's name, SubItems expression, and driven status."""
        idx = self.df[self.df["ID"] == task_id].index[0]
        self.df.at[idx, "SubItems"] = subitems_expr
        self.df.at[idx, "Name"] = name.strip() or f"Task {task_id}"
        self.df.at[idx, "Driven"] = driven
        self.update_derived_fields()
        self.mark_unsaved()
    
    
    # === Progress Bar Operations ===
    
    def update_progress_bar_subitems(self, pb_id, name, subitems_str):
        """Update a progress bar's name and SubItems."""
        if pb_id in self.df["ID"].values:
            idx = self.df[self.df["ID"] == pb_id].index[0]
        else:
            # New progress bar
            self.df = pd.concat([self.df, pd.DataFrame([{
                "ID": pb_id,
                "Name": name,
                "Type": "ProgressBar", 
                "Rank": self.df["Rank"].max() + 1 if not self.df.empty else 1,
                "Complete": False,
                "Driven": True,
                "SubItems": subitems_str,
                "Archived": False
            }])], ignore_index=True)
            idx = self.df[self.df["ID"] == pb_id].index[0]
        
        self.df.at[idx, "SubItems"] = subitems_str
        self.df.at[idx, "Name"] = name.strip()
        self.update_derived_fields()
        self.mark_unsaved()
    
    # === General Operations ===
    
    def swap_ranks(self, id1, id2):
        """Swap display order between two items."""
        i1 = self.df[self.df["ID"] == id1].index[0]
        i2 = self.df[self.df["ID"] == id2].index[0]
        r1, r2 = self.df.at[i1, "Rank"], self.df.at[i2, "Rank"]
        
        # Only swap if ranks are actually different
        if r1 != r2:
            self.df.at[i1, "Rank"], self.df.at[i2, "Rank"] = r2, r1
            self.update_derived_fields()
            self.mark_unsaved()
            return True  # Signal that refresh is needed
        return False  # No refresh needed
    
    def get_all_nested_children(self, item_id, visited=None):
        """Recursively get all nested children of a progress bar or task."""
        if visited is None:
            visited = set()

        if item_id in visited:
            return []

        visited.add(item_id)
        row = self.get_item_by_id(item_id)
        if row is None:
            return []

        children = []

        if row["Type"] == "ProgressBar":
            subitems = str(row.get("SubItems", ""))
            for item in subitems.split(";"):
                if ":" not in item:
                    continue
                try:
                    sid, _ = item.split(":")
                    sid = int(sid.strip())
                    if sid in visited:
                        continue
                    if self.is_shared_dependency(sid, item_id):
                        continue  # ⚠️ skip shared dependencies
                    sub_row = self.get_item_by_id(sid)
                    if sub_row:
                        children.append(sub_row)
                        children.extend(self.get_all_nested_children(sid, visited))
                except Exception as e:
                    print(f"[DEBUG] Error parsing progress bar SubItems: {e}")

        elif row["Type"] == "Task":
            subitems = str(row.get("SubItems", ""))
            tokens = re.findall(r'\b\d+\b', subitems)
            for tid in tokens:
                try:
                    tid = int(tid)
                    if tid in visited:
                        continue
                    if self.is_shared_dependency(tid, item_id):
                        continue  # ⚠️ skip shared dependencies
                    sub_row = self.get_item_by_id(tid)
                    if sub_row:
                        children.append(sub_row)
                        children.extend(self.get_all_nested_children(tid, visited))
                except Exception as e:
                    print(f"[DEBUG] Error parsing task SubItems: {e}")

        return children
    
    def get_direct_children(self, item_id):
        """
        Get only the direct children (not nested) of an item.
        Returns a list of dictionaries with child info.
        """
        children = []
        row = self.get_item_by_id(item_id)
        if row is None:
            return children
        
        if row["Type"] == "ProgressBar":
            subitems = str(row.get("SubItems", ""))
            for item in subitems.split(";"):
                if ":" in item:
                    try:
                        sid, weight = item.split(":")
                        sid = int(sid.strip())
                        child_row = self.get_item_by_id(sid)
                        if child_row is not None and not child_row["Archived"]:
                            children.append({
                                "id": sid,
                                "name": child_row["Name"],
                                "type": child_row["Type"],
                                "weight": int(weight.strip())
                            })
                    except (ValueError, TypeError):
                        continue
        elif row["Type"] == "Task":
            expr = str(row.get("SubItems", ""))
            tokens = set(re.findall(r'\b\d+\b', expr))
            for tid_str in tokens:
                try:
                    tid = int(tid_str)
                    if tid != item_id:  # Don't include self-references
                        child_row = self.get_item_by_id(tid)
                        if child_row is not None and not child_row["Archived"]:
                            children.append({
                                "id": tid,
                                "name": child_row["Name"],
                                "type": child_row["Type"],
                                "weight": None
                            })
                except (ValueError, TypeError):
                    continue
        
        return children
    
    def is_shared_dependency(self, child_id, current_parent_id):
        """Check if child_id is used in more than one non-archived parent."""
        usage_count = 0
        for _, row in self.df[~self.df["Archived"]].iterrows():
            if row["ID"] == current_parent_id:
                continue
            subitems = str(row.get("SubItems", ""))
            if row["Type"] == "ProgressBar":
                if any(str(child_id) == s.split(":")[0].strip() for s in subitems.split(";") if ":" in s):
                    usage_count += 1
            elif row["Type"] == "Task":
                tokens = re.findall(r'\b\d+\b', subitems)
                if str(child_id) in tokens:
                    usage_count += 1
            if usage_count > 0:
                return True
        return False
    
    def archive_item(self, item_id):
        """Archive an item and return info about dependencies."""
        # Find all parents that include this ID in SubItems
        parents = self.df[~self.df["Archived"] & (self.df["ID"] != item_id)]
        upstream = []

        for _, row in parents.iterrows():
            subitems = str(row.get("SubItems", ""))
            if row["Type"] == "ProgressBar":
                for item in subitems.split(";"):
                    if ":" in item:
                        sid, _ = item.split(":")
                        if int(sid.strip()) == item_id:
                            upstream.append(row)
            elif row["Type"] == "Task":
                tokens = re.findall(r'\b\d+\b', subitems)
                if str(item_id) in tokens:
                    upstream.append(row)

        # Get direct children for archive warning (not all nested)
        direct_children = self.get_direct_children(item_id)
        # Get all nested children for actual archiving
        all_nested_children = self.get_all_nested_children(item_id)
        
        return upstream, direct_children, all_nested_children
    
    def confirm_archive_item(self, item_id, archive_children=False, children_to_archive=None):
        """Actually perform the archive operation."""
        if children_to_archive is None:
            _, children, _ = self.archive_item(item_id)
            children_to_archive = [child["id"] for child in children] if archive_children else []
        
        # Archive specified children
        for cid in children_to_archive:
            child_idx = self.df[self.df["ID"] == cid].index
            if len(child_idx) > 0:
                self.df.at[child_idx[0], "Archived"] = True

        # Archive the main item
        idx = self.df[self.df["ID"] == item_id].index[0]
        self.df.at[idx, "Archived"] = True
        self.mark_unsaved()
        self.update_derived_fields()
    
    def unarchive_item(self, item_id):
        """Unarchive an item and return info about dependencies."""
        row = self.df[self.df["ID"] == item_id].iloc[0]
        children = []

        # Detect children
        if row["Type"] == "ProgressBar":
            subitems = str(row.get("SubItems", ""))
            for item in subitems.split(";"):
                if ":" in item:
                    sid, _ = item.split(":")
                    sid = int(sid.strip())
                    if self.df[self.df["ID"] == sid].iloc[0]["Archived"]:
                        children.append(sid)
        elif row["Type"] == "Task":
            expr = str(row.get("SubItems", ""))
            tokens = set(re.findall(r'\b\d+\b', expr))
            for tid in tokens:
                tid = int(tid)
                if tid != item_id and self.df[self.df["ID"] == tid].iloc[0]["Archived"]:
                    children.append(tid)
        
        return children
    
    def confirm_unarchive_item(self, item_id, unarchive_children=False):
        """Actually perform the unarchive operation."""
        children = self.unarchive_item(item_id)
        
        if unarchive_children:
            for cid in children:
                self.df.at[self.df[self.df["ID"] == cid].index[0], "Archived"] = False

        # Unarchive the main item
        idx = self.df[self.df["ID"] == item_id].index[0]
        self.df.at[idx, "Archived"] = False
        self.mark_unsaved()
        self.update_derived_fields()
    
    def delete_item_permanently(self, item_id):
        """Permanently delete an item from the dataframe."""
        self.df = self.df[self.df["ID"] != item_id]
        self.mark_unsaved()
        self.update_derived_fields()
    
    # === Data Access Methods ===
    
    def get_tasks(self, archived=False):
        """Get all tasks, optionally filtering by archive status."""
        return self.df[(self.df["Type"] == "Task") & (self.df["Archived"] == archived)].sort_values(by="Rank")
    
    def get_progress_bars(self, archived=False):
        """Get all progress bars, optionally filtering by archive status."""
        return self.df[(self.df["Type"] == "ProgressBar") & (self.df["Archived"] == archived)].sort_values(by="Rank")
    
    def get_item_by_id(self, item_id):
        """Get a specific item by ID."""
        try:
            return self.df[self.df["ID"] == item_id].iloc[0]
        except IndexError:
            return None
    
    def get_task_id_to_name_map(self):
        return {
            int(r["ID"]): r["Name"]
            for _, r in self.df[self.df["Type"] == "Task"].iterrows()
            if pd.notna(r["ID"]) and pd.notna(r["Name"])
        }

    
    def get_task_name_to_id_map(self):
        """Get mapping of task names to IDs for expression parsing."""
        return {r["Name"]: int(r["ID"]) for _, r in self.df[self.df["Type"] == "Task"].iterrows()}
    
    def create_new_task_for_popup(self, popup_stack=None):
        """
        Generate a new task and return (new_id, task_data_dict),
        including all necessary default fields.
        """
        existing_ids = set(self.df["ID"])
        existing_ranks = set(self.df["Rank"])

        if popup_stack:
            existing_ids.update(popup_stack.temp_data.keys())
            for data in popup_stack.temp_data.values():
                if data.get("Type") == "Task" and "Rank" in data:
                    try:
                        existing_ranks.add(int(data["Rank"]))
                    except:
                        pass

        new_id = max(existing_ids) + 1 if existing_ids else 1
        new_rank = max(existing_ranks) + 1 if existing_ranks else 1

        new_task = {
            "ID": new_id,
            "Type": "Task",
            "Name": f"New Task {new_id}",
            "SubItems": "",
            "Driven": False,
            "Complete": 0,
            "Evaluated Complete": 0,
            "Archived": 0,
            "Rank": new_rank
        }

        return new_id, new_task
    
    def create_new_progress_bar_for_popup(self, popup_stack=None):
        """
        Generate a new progress bar and return (new_id, pb_data_dict),
        including all necessary default fields.
        """
        existing_ids = set(self.df["ID"])
        existing_ranks = set(self.df["Rank"])

        if popup_stack:
            existing_ids.update(popup_stack.temp_data.keys())
            for data in popup_stack.temp_data.values():
                if data.get("Type") == "ProgressBar" and "Rank" in data:
                    try:
                        existing_ranks.add(int(data["Rank"]))
                    except:
                        pass

        new_id = max(existing_ids) + 1 if existing_ids else 1
        new_rank = max(existing_ranks) + 1 if existing_ranks else 1

        new_pb = {
            "ID": new_id,
            "Type": "ProgressBar",
            "Name": f"New Progress Bar {new_id}",
            "SubItems": "",
            "Archived": False,
            "Rank": new_rank,
            "Progress (%)": 0.0
        }

        return new_id, new_pb


    
    def add_task_from_popup(self, task_id, task_data):
        """
        Commit a new task to the DataFrame, filling in all required columns.
        """
        try:
            task_id = int(task_id)
            if isinstance(task_id, bool):  # avoid bools being interpreted as ints
                raise ValueError("Task ID must not be a boolean")
        except (ValueError, TypeError):
            raise ValueError(f"Task ID must be an integer-like value, got {task_id!r}")


        if task_id in set(self.df["ID"]):
            print(f"[MODEL] Task {task_id} already exists — skipping")
            return

        # Fill in missing fields with defaults
        defaults = {
            "Complete": 0,
            "Evaluated Complete": 0,
            "Archived": 0,
            "SubItems": "",
            "Driven": True,
            "Rank": int(self.df["Rank"].max()) + 1 if not self.df.empty else 1
        }

        for key, default_value in defaults.items():
            task_data.setdefault(key, default_value)

        task_data["ID"] = int(task_id)
        task_data["Rank"] = int(task_data.get("Rank", 1))

        self.df.loc[len(self.df)] = task_data
        print(f"[MODEL] Added new task {task_id} to DataFrame")

    def get_next_rank(self, item_type):
        """Return the next available rank for the given item type."""
        df_type = self.df[self.df["Type"] == item_type]
        if df_type.empty:
            return 1
        return int(df_type["Rank"].max()) + 1
    
    def add_progress_bar_from_popup(self, pb_id, pb_data):
        """
        Commit a new progress bar to the DataFrame, filling in all required columns.
        """
        try:
            pb_id = int(pb_id)
            if isinstance(pb_id, bool):
                raise ValueError("Progress Bar ID must not be a boolean")
        except (ValueError, TypeError):
            raise ValueError(f"Progress Bar ID must be an integer-like value, got {pb_id!r}")

        if pb_id in set(self.df["ID"]):
            print(f"[MODEL] Progress Bar {pb_id} already exists — skipping")
            return

        defaults = {
            "Archived": False,
            "SubItems": "",
            "Progress (%)": 0.0,
            "Rank": int(self.df["Rank"].max()) + 1 if not self.df.empty else 1
        }

        for key, default_value in defaults.items():
            pb_data.setdefault(key, default_value)

        pb_data["ID"] = int(pb_id)
        pb_data["Rank"] = int(pb_data.get("Rank", 1))

        self.df.loc[len(self.df)] = pb_data
        print(f"[MODEL] Added new progress bar {pb_id} to DataFrame")

