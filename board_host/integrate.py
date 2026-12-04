"""Add the two integration calls to the deployed copy of the existing board."""
import ast
from pathlib import Path

p = Path("app.py")
source = p.read_text()
tree = ast.parse(source)
lines = source.splitlines(keepends=True)
edits = []
for node in ast.walk(tree):
    if isinstance(node, ast.Assign) and isinstance(node.value, ast.Call) and isinstance(node.value.func, ast.Name) and node.value.func.id == "require_login":
        if ast.unparse(node.targets[0]).strip("()") != "username, role, technician":
            raise ValueError("Unexpected require_login variables; see SETUP.md.")
        edits.append((node.end_lineno, "from board_host.push import enrol, notify_assignment\nenrol(username, role, technician)\nif notice := st.session_state.pop('board_push_notice', ''):\n    st.warning(notice)\n"))
    if isinstance(node, ast.Expr) and isinstance(node.value, ast.Call) and isinstance(node.value.func, ast.Name) and node.value.func.id == "publish_assignment":
        tech, task = node.value.args[:2]
        edits.append((node.end_lineno, " " * node.col_offset + f"notify_assignment({ast.unparse(tech)}, {ast.unparse(task)})\n"))
if len(edits) != 2:
    raise ValueError("Expected one login and one publish_assignment call. Check your app.py.")
for line, addition in sorted(edits, reverse=True):
    lines.insert(line, addition)
result = "".join(lines)
compile(result, "app.py", "exec")
p.write_text(result)
