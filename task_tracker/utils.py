"""
Expression utilities for task dependencies.
Focused only on boolean expression parsing, validation, and formatting.
CSV parsing utilities kept for compatibility with the existing model code.
"""
import re


# === CSV Parsing Utilities (compat) ===
def parse_complete(value):
    """Convert a cell value to a boolean or None for task completion."""
    if value == "":
        return None
    s = str(value).strip().lower()
    if s in {"true", "1"}:
        return True
    if s in {"false", "0"}:
        return False
    return None  # Fallback: treat as undetermined


def parse_driven(value):
    """Convert a cell value to a boolean indicating driven/manual."""
    s = str(value).strip().lower()
    if s in {"true", "1"}:
        return True
    if s in {"false", "0"}:
        return False
    # Default to driven if unknown (keeps legacy behavior)
    return True


# === SubItems Expression Validator (basic) ===
def validate_subitems_expression(expr, valid_ids):
    """
    Basic validation for an ID-based boolean expression:
    - Allowed chars only
    - All referenced IDs exist
    """
    expr = str(expr or "")
    allowed = set("0123456789&|!() ")
    if not all(c in allowed for c in expr):
        return False, "Expression contains invalid characters."

    for tok in re.findall(r"\b\d+\b", expr):
        if int(tok) not in valid_ids:
            return False, f"Task ID {tok} not found."

    return True, "Valid"


# === Advanced Expression Validator (proper precedence) ===
def advanced_validate_expression(expr, valid_ids):
    """
    Full parser for boolean expressions with correct operator precedence.
    Grammar (IDs are operands):
      expr    := and_term ( '|' and_term )*
      and_term:= primary ( '&' primary )*
      primary := ID | '!' primary | '(' expr ')'
    """
    expr = str(expr or "").strip()
    if not expr:
        return False, "Expression is empty."

    tokens = re.findall(r"\d+|[&|!()]", expr)
    pos = 0

    def parse_primary():
        nonlocal pos
        if pos >= len(tokens):
            return False, "Unexpected end of expression."

        t = tokens[pos]
        if t == "(":
            pos += 1
            ok, msg = parse_expression()
            if not ok:
                return False, msg
            if pos >= len(tokens) or tokens[pos] != ")":
                return False, "Missing closing parenthesis."
            pos += 1
            return True, ""
        if t == "!":
            pos += 1
            return parse_primary()
        if t.isdigit():
            tid = int(t)
            if tid not in valid_ids:
                return False, f"Invalid task ID: {tid}"
            pos += 1
            return True, ""
        return False, f"Unexpected token: {t}"

    def parse_and_term():
        nonlocal pos
        ok, msg = parse_primary()
        if not ok:
            return False, msg
        while pos < len(tokens) and tokens[pos] == "&":
            pos += 1
            ok, msg = parse_primary()
            if not ok:
                return False, msg
        return True, ""

    def parse_expression():
        nonlocal pos
        ok, msg = parse_and_term()
        if not ok:
            return False, msg
        while pos < len(tokens) and tokens[pos] == "|":
            pos += 1
            ok, msg = parse_and_term()
            if not ok:
                return False, msg
        return True, ""

    ok, msg = parse_expression()
    if not ok:
        return False, msg
    if pos != len(tokens):
        return False, "Unexpected tokens at end of expression."
    return True, "Valid"


# === Task Evaluation ===
def evaluate_task(task_id, df, complete_dict):
    """
    Evaluate whether a task is complete based on its SubItems logic,
    or just return the manual status if not driven.
    NOTE: This version is non-recursive for driven tasks (legacy behavior).
    The model has its own recursive variant for derived-fields; keep this for compatibility.
    """
    row = df.loc[df["ID"] == task_id].iloc[0]
    if not row["Driven"]:
        return bool(row["Complete"])

    expr = str(row.get("SubItems", ""))
    try:
        tokens = re.findall(r"\d+|[&|!()]", expr)
        translated = []
        for t in tokens:
            if t.isdigit():
                translated.append(str(bool(complete_dict.get(int(t), False))))
            elif t == "&":
                translated.append(" and ")
            elif t == "|":
                translated.append(" or ")
            elif t == "!":
                translated.append(" not ")
            else:  # parentheses
                translated.append(t)
        return bool(eval("".join(translated)))
    except Exception:
        return False


# === Progress Bar Computation ===
def compute_progress(pb_id, df, complete_dict, prog_cache):
    """
    Weighted progress for a ProgressBar by summing subitems:
      - Task → uses 'Evaluated Complete' boolean
      - ProgressBar → recursive compute_progress
    """
    if pb_id in prog_cache:
        return prog_cache[pb_id]

    try:
        row = df.loc[df["ID"] == pb_id].iloc[0]
    except IndexError:
        return 0

    if row["Type"] != "ProgressBar":
        return 0

    subitems_str = str(row.get("SubItems", "")).strip()
    if not subitems_str:
        return 0

    total_w = 0
    done_w = 0

    for item in subitems_str.split(";"):
        if ":" not in item:
            continue
        try:
            sub_id_str, w_str = item.split(":")
            sub_id = int(sub_id_str.strip())
            w = int(w_str.strip())
        except ValueError:
            continue

        total_w += w
        sub_rows = df[df["ID"] == sub_id]
        if sub_rows.empty:
            continue

        sub_row = sub_rows.iloc[0]
        if sub_row["Type"] == "Task":
            completed = bool(sub_row["Evaluated Complete"])
        elif sub_row["Type"] == "ProgressBar":
            completed = compute_progress(sub_id, df, complete_dict, prog_cache) >= 100
        else:
            completed = False

        if completed:
            done_w += w

    if total_w == 0:
        return 0

    percent = (done_w / total_w) * 100.0
    prog_cache[pb_id] = round(percent, 2)
    return prog_cache[pb_id]


# === Expression Formatting / Tokenization ===
def format_expression_readable(expr, id_to_name_map):
    """
    Convert an ID-based expression into a readable form using task names.
    Returns '(No dependencies)' when empty for nicer UI.
    """
    expr = str(expr or "").strip()
    if not expr:
        return "(No dependencies)"

    def replace_id(match):
        tid = int(match.group(0))
        return id_to_name_map.get(tid, f"Task {tid}")

    expr_named = re.sub(r"\b\d+\b", replace_id, expr)
    return (
        expr_named
        .replace("&", " AND ")
        .replace("|", " OR ")
        .replace("!", " NOT ")
    )


def tokenize_expression(expr, id_to_name_map):
    """
    Convert an ID-based expression into an editable token list:
    - Task IDs → task names
    - &, |, ! → AND, OR, NOT
    - parentheses kept
    """
    tokens = re.findall(r"\d+|[&|!()]", str(expr or ""))
    out = []
    for t in tokens:
        if t.isdigit():
            out.append(id_to_name_map.get(int(t), f"Task {t}"))
        elif t == "&":
            out.append("AND")
        elif t == "|":
            out.append("OR")
        elif t == "!":
            out.append("NOT")
        else:  # '(' or ')'
            out.append(t)
    return out


def tokens_to_id_expression(token_list, name_to_id_map):
    """
    Convert a token list (task names + operators) to an ID-based expression string.
    Accepts 'AND'/'OR'/'NOT' (any case) and parentheses.
    Unknown tokens are kept as-is to avoid silent data loss.
    """
    converted = []
    for t in token_list:
        up = str(t).upper()
        if up in {"AND", "OR", "NOT"}:
            converted.append({"AND": "&", "OR": "|", "NOT": "!"}[up])
        elif t in {"(", ")"}:
            converted.append(t)
        elif t in name_to_id_map:
            converted.append(str(name_to_id_map[t]))
        else:
            converted.append(t)  # fallback for unknowns (safer in editor)
    return " ".join(converted)


def extract_task_ids_from_expr(expr):
    """Return a set of unique task IDs (ints) referenced in an ID-based expression."""
    return {int(tok) for tok in re.findall(r"\b\d+\b", str(expr or ""))}


def normalize_bool_column(series):
    """
    Normalize a pandas Series to boolean (True/False) from mixed inputs.
    Strings: true/yes/1 → True; false/no/0/"" → False. Numbers: 0/1.
    """
    def to_bool(val):
        if isinstance(val, bool):
            return val
        if isinstance(val, str):
            s = val.strip().lower()
            if s in {"true", "yes", "1"}:
                return True
            if s in {"false", "no", "0", ""}:
                return False
        try:
            return bool(int(val))
        except Exception:
            return False

    return series.map(to_bool).astype(bool)
