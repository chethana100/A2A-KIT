"""Agent B: a tiny calculator + unit converter. Plain Python, no LLM, no framework."""
import ast
import asyncio
import operator
import re

from a2a_kit import Failed, Final, NeedInput, Progress, TaskInput

_OPS = {ast.Add: operator.add, ast.Sub: operator.sub, ast.Mult: operator.mul,
        ast.Div: operator.truediv, ast.Pow: operator.pow, ast.USub: operator.neg}
_TO_BASE = {"km": 1000.0, "m": 1.0, "mi": 1609.344, "miles": 1609.344, "mile": 1609.344, "ft": 0.3048}


def safe_eval(expr: str) -> float:
    def walk(n):
        if isinstance(n, ast.Expression):
            return walk(n.body)
        if isinstance(n, ast.Constant) and isinstance(n.value, (int, float)):
            return n.value
        if isinstance(n, ast.BinOp) and type(n.op) in _OPS:
            return _OPS[type(n.op)](walk(n.left), walk(n.right))
        if isinstance(n, ast.UnaryOp) and type(n.op) in _OPS:
            return _OPS[type(n.op)](walk(n.operand))
        raise ValueError("unsupported expression")
    return walk(ast.parse(expr, mode="eval"))


class CalculatorAgent:
    async def handle(self, task: TaskInput):
        text = task.text.strip().lower()
        # multi-turn: the previous turn asked "convert to which unit?"
        if task.history and "which unit" in task.history[-1].text.lower():
            earlier = next((t.text for t in reversed(task.history) if t.role == "user"), "")
            text = f"{earlier} to {text}"

        m = re.match(r"convert\s+([\d.]+)\s*([a-z]+)(?:\s+to\s+([a-z]+))?$", text)
        if m:
            value, src, dst = float(m[1]), m[2], m[3]
            if dst is None:
                yield NeedInput("Convert to which unit? (km, m, mi, ft)")
                return
            if src not in _TO_BASE or dst not in _TO_BASE:
                yield Failed(f"I only know these units: {', '.join(sorted(_TO_BASE))}")
                return
            yield Progress(f"Converting {value:g} {src} to {dst}...")
            await asyncio.sleep(0.3)
            out = value * _TO_BASE[src] / _TO_BASE[dst]
            yield Final(text=f"{value:g} {src} = {out:.2f} {dst}", data={"value": round(out, 4), "unit": dst})
            return

        yield Progress("Evaluating expression...")
        try:
            result = safe_eval(text)
        except Exception:
            yield Failed("I can convert units ('convert 10 km to mi') or evaluate maths ('2+3*4').")
            return
        yield Final(text=f"{text} = {result:g}", data={"value": result})
