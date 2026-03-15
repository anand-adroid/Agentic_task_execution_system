"""Arithmetic expression evaluator using AST parsing (no eval)."""

import ast
import operator
import re

from .base import BaseTool, ToolResult

# Allowed operators (everything else gets rejected)
_SAFE_OPERATORS = {
    ast.Add: operator.add,
    ast.Sub: operator.sub,
    ast.Mult: operator.mul,
    ast.Div: operator.truediv,
    ast.FloorDiv: operator.floordiv,
    ast.Mod: operator.mod,
    ast.Pow: operator.pow,
    ast.USub: operator.neg,
    ast.UAdd: operator.pos,
}


def _safe_eval(node: ast.AST) -> float | int:
    """Walk the AST and evaluate using only whitelisted arithmetic ops."""
    if isinstance(node, ast.Expression):
        return _safe_eval(node.body)
    if isinstance(node, ast.Constant) and isinstance(node.value, (int, float)):
        return node.value
    if isinstance(node, ast.BinOp):
        op_func = _SAFE_OPERATORS.get(type(node.op))
        if op_func is None:
            raise ValueError(f"Unsupported operator: {type(node.op).__name__}")
        left = _safe_eval(node.left)
        right = _safe_eval(node.right)
        if isinstance(node.op, ast.Div) and right == 0:
            raise ZeroDivisionError("Division by zero")
        # cap exponent size to avoid hanging on huge numbers
        if isinstance(node.op, ast.Pow) and isinstance(right, (int, float)) and abs(right) > 1000:
            raise ValueError("Exponent too large (max 1000). Reduce the exponent.")
        return op_func(left, right)
    if isinstance(node, ast.UnaryOp):
        op_func = _SAFE_OPERATORS.get(type(node.op))
        if op_func is None:
            raise ValueError(f"Unsupported operator: {type(node.op).__name__}")
        return op_func(_safe_eval(node.operand))
    raise ValueError(f"Unsupported expression element: {type(node).__name__}")


class CalculatorTool(BaseTool):
    name = "CalculatorTool"
    description = (
        "Evaluates arithmetic expressions safely. Supports +, -, *, /, "
        "//, %, and ** (power). Example: '3 + 5 * 2'"
    )
    keywords = [
        "calculate", "math", "add", "subtract", "multiply", "divide",
        "sum", "plus", "minus", "times", "power", "modulo",
        "+", "-", "*", "/",
    ]

    def execute(self, task_input: str) -> ToolResult:
        expression = self._extract_expression(task_input)
        if not expression:
            return ToolResult(
                success=False,
                output=None,
                error="Could not find a valid arithmetic expression in the input.",
            )
        try:
            tree = ast.parse(expression, mode="eval")
            result = _safe_eval(tree)
            # Return int when possible for cleaner output
            if isinstance(result, float) and result == int(result):
                result = int(result)
            return ToolResult(
                success=True,
                output=result,
                metadata={"expression": expression},
            )
        except ZeroDivisionError:
            return ToolResult(success=False, output=None, error="Division by zero.")
        except (ValueError, SyntaxError, TypeError) as exc:
            return ToolResult(
                success=False,
                output=None,
                error=f"Invalid expression '{expression}': {exc}",
            )
        except Exception as exc:
            return ToolResult(
                success=False,
                output=None,
                error=f"Calculation error: {exc}",
            )

    @staticmethod
    def _extract_expression(task_input: str) -> str:
        """Pull the math expression out of natural-language input."""
        match = re.search(r"[\d(][\d\s\+\-\*/\.\(\)%]+[\d)]", task_input)
        if match:
            expr = match.group(0).strip()
            # Must contain at least one arithmetic operator to be a real expression
            if re.search(r"[\+\-\*/\%]", expr):
                return expr

        # Fallback: strip common preamble words
        cleaned = re.sub(
            r"(?i)^(calculate|compute|evaluate|what is|solve|find)\s+",
            "",
            task_input.strip(),
        )
        # Validate it looks numeric-ish AND contains an operator
        if re.match(r"^[\d\s\+\-\*/\.\(\)%]+$", cleaned) and re.search(
            r"[\+\-\*/\%]", cleaned
        ):
            return cleaned.strip()
        return ""
