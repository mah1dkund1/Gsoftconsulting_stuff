"""Lab 3: counts the lines of code in the hand-written loop and in the LangChain agent.

Run: python count_lines.py
A line counts if it is not blank, not a comment on its own, and not inside a docstring.
Both files do the same job: the tool and its arguments check, the model call, the loop, the error handling and the trace.
"""

import ast
import io
import tokenize
from pathlib import Path

HERE = Path(__file__).parent
FILES = {
    "Lab 2, hand-written loop": HERE.parent / "lab2_tool_loop" / "tool_loop.py",
    "Lab 3, LangChain agent": HERE / "agent.py",
}


def code_lines(path: Path) -> int:
    source = path.read_text(encoding="utf-8")
    docstring_lines = set()
    for node in ast.walk(ast.parse(source)):
        if isinstance(node, (ast.Module, ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef)):
            first = node.body[0] if node.body else None
            if isinstance(first, ast.Expr) and isinstance(getattr(first, "value", None), ast.Constant) and isinstance(first.value.value, str):
                docstring_lines.update(range(first.lineno, first.end_lineno + 1))
    comment_only = set()
    for token in tokenize.generate_tokens(io.StringIO(source).readline):
        if token.type == tokenize.COMMENT and token.line.strip().startswith("#"):
            comment_only.add(token.start[0])
    return sum(
        1
        for number, line in enumerate(source.splitlines(), 1)
        if line.strip() and number not in docstring_lines and number not in comment_only
    )


for label, path in FILES.items():
    print(f"{label}: {code_lines(path)} lines of code ({path.name})")
