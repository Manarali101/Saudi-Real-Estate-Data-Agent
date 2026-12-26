"""Compare an agent result with the reference answer by the values returned, not by the SQL text."""
from itertools import permutations

def same(a, b):
    num = lambda x: isinstance(x, (int, float)) and not isinstance(x, bool)
    if num(a) and num(b): return abs(a - b) <= max(0.005 * abs(b), 0.0051)
    if num(a) != num(b):                         # '2025' against 2025
        try: return float(a) == float(b)
        except (TypeError, ValueError): return False
    return str(a).strip()[:10 if str(b)[:4].isdigit() else None] == str(b).strip()

def rows_match(pred, gold, ordered):
    if len(pred) != len(gold): return False
    if ordered: return all(all(same(x, y) for x, y in zip(p, g)) for p, g in zip(pred, gold))
    left = list(pred)
    for g in gold:
        hit = next((p for p in left if all(same(x, y) for x, y in zip(p, g))), None)
        if hit is None: return False
        left.remove(hit)
    return True

def correct(item, out):
    if item["expect"] != "answer": return out["action"] == item["expect"]
    if out["action"] != "answer": return False
    gold, pred = item["answer"], out["rows"]
    w = len(pred[0])
    if w > 9: return False
    ordered = item["kind"] == "ranking"          # order matters only when a ranking was asked for
    for cols in permutations(range(w), min(len(gold[0]), w)):
        if len(cols) == len(gold[0]) and rows_match([[r[c] for c in cols] for r in pred], gold, ordered): return True
    if len(pred) == 1 and len(gold) > 1 and w >= len(gold) and len(gold[0]) == 2:   # one wide row instead of a list
        return rows_match([[v] for v in pred[0] if not isinstance(v, str)], [[g[1]] for g in gold], False)
    return False
