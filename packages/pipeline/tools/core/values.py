"""Values that pass between nodes, not files: what they are called, and the arithmetic of them.

This is part of the node engine, so it knows nothing of games.
"""

from __future__ import annotations

import ast
import math
import operator

# What a setting of each Python type takes from a connection, as port types.
TAKES = {str: "string", int: "int", float: "float|int", bool: "boolean"}
LIMIT = 1e18
SCRIPT_LIMIT = 20_000  # characters of a script a node may hold
NUMBERED = r"\d+"  # the suffix of a port that can be repeated


def _power(base: float, exponent: float) -> float:
    if abs(base) > 1 and exponent * math.log10(abs(base)) > math.log10(LIMIT):
        raise ValueError("the result is too large")
    return base ** exponent


_BINARY = {ast.Add: operator.add, ast.Sub: operator.sub, ast.Mult: operator.mul, ast.Div: operator.truediv,
           ast.FloorDiv: operator.floordiv, ast.Mod: operator.mod, ast.Pow: _power}
_UNARY = {ast.UAdd: operator.pos, ast.USub: operator.neg, ast.Not: operator.not_}
_COMPARE = {ast.Eq: operator.eq, ast.NotEq: operator.ne, ast.Lt: operator.lt, ast.LtE: operator.le,
            ast.Gt: operator.gt, ast.GtE: operator.ge}
_CALLS = {"abs": abs, "min": min, "max": max, "round": round, "int": int, "float": float,
          "floor": math.floor, "ceil": math.ceil, "sqrt": math.sqrt}


def _value(node: ast.AST, names: dict) -> float:
    if isinstance(node, ast.Constant) and isinstance(node.value, (int, float)):
        found = node.value
    elif isinstance(node, ast.Name) and node.id in names:
        found = names[node.id]
    elif isinstance(node, ast.BinOp) and type(node.op) in _BINARY:
        found = _BINARY[type(node.op)](_value(node.left, names), _value(node.right, names))
    elif isinstance(node, ast.UnaryOp) and type(node.op) in _UNARY:
        found = _UNARY[type(node.op)](_value(node.operand, names))
    elif isinstance(node, ast.BoolOp):
        parts = (_value(part, names) for part in node.values)
        found = all(parts) if isinstance(node.op, ast.And) else any(parts)
    elif isinstance(node, ast.Compare) and all(type(op) in _COMPARE for op in node.ops):
        left, found = _value(node.left, names), True
        for op, right in zip(node.ops, node.comparators):
            right = _value(right, names)
            found, left = found and _COMPARE[type(op)](left, right), right
    elif isinstance(node, ast.IfExp):
        found = _value(node.body if _value(node.test, names) else node.orelse, names)
    elif (isinstance(node, ast.Call) and isinstance(node.func, ast.Name) and node.func.id in _CALLS
          and not node.keywords):
        found = _CALLS[node.func.id](*(_value(a, names) for a in node.args))
    else:
        raise ValueError(f"cannot work out {ast.dump(node)[:40]}; use numbers, {', '.join(names)}, "
                         f"+ - * / // % **, comparisons, `x if y else z` and {', '.join(_CALLS)}")
    if not isinstance(found, (int, float)) or not abs(found) <= LIMIT:
        raise ValueError("the result is not a number Apollo can hold")
    return found


def calculate(expression: str, names: dict[str, float]) -> float:
    """What an arithmetic expression comes to. It is read, never executed."""
    if len(expression) > 500:
        raise ValueError("an expression has at most 500 characters")
    try:
        return _value(ast.parse(expression.strip(), mode="eval").body, names)
    except (SyntaxError, ZeroDivisionError, TypeError, OverflowError, RecursionError) as e:
        raise ValueError(f"{expression!r}: {e}") from None
