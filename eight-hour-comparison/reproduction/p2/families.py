"""Authored development contracts, clean implementations and semantic fault operators."""
from random import Random


FAMILIES = {
"ledger": {
"description": """Process a stream of [command, account, amount] events in order. A new account starts at opening.
A nonnegative deposit adds. A nonnegative withdrawal subtracts only when the resulting balance is at least
floor. Reset replaces only the named account's balance with opening. Zero and negative amounts must obey
these same rules (negative deposit/withdrawal is ignored). After every event return a history entry of
[account's current balance, sum of balances for accounts seen so far]. Read config/policy.json per solve call.""",
"rules": '''def change(balance, operation, amount, policy):
    if operation == "reset":
        return policy["opening"]
    if amount < 0:
        return balance
    if operation == "deposit":
        return balance + amount
    candidate = balance - amount
    if candidate >= policy["floor"]:
        return candidate
    return balance
''',
"main": '''from src.rules import change

def solve(events):
    policy = read_policy()
    balances = {}
    history = []
    for op, name, amount in events:
        current = balances.get(name, policy["opening"])
        updated = change(current, op, amount, policy)
        balances[name] = updated
        history.append([updated, sum(balances.values())])
    return history
''',
"mutations": [
("rules","return policy[\"opening\"]","return balance"),
("rules","if amount < 0:","if amount > 0:"),
("rules","return balance + amount","return balance - amount"),
("rules","candidate >= policy","candidate > policy"),
("main","balances.get(name, policy[\"opening\"])","balances.get(name, 0)"),
("main","balances[name] = updated","balances.setdefault(name, updated)"),
("main","sum(balances.values())","len(balances)"),
],
"policies":[{"opening":3,"floor":0},{"opening":5,"floor":-2},{"opening":4,"floor":1}],
},
"spans": {
"description": """Return the union of closed integer intervals after clipping each to the configured [low, high].
Discard reversed or completely outside intervals. Sort by starting coordinate. Merge intervals whose start is
at most the previous end plus join_gap (0 permits touching endpoints, 1 also joins adjacent integer points).
Never shrink the merged interval when the next one is contained. Return [[left,right], ...] and leave the
caller's input unchanged. Read config/policy.json per solve call.""",
"rules": '''def clip(start, stop, policy):
    if start > stop:
        return None
    left = max(start, policy["low"])
    right = min(stop, policy["high"])
    if left <= right:
        return [left, right]
    return None
''',
"main": '''from src.rules import clip

def solve(spans):
    policy = read_policy()
    valid = []
    for start, stop in spans:
        part = clip(start, stop, policy)
        if part is not None:
            valid.append(part)
    result = []
    for left, right in sorted(valid):
        if result and left <= result[-1][1] + policy["join_gap"]:
            result[-1][1] = max(result[-1][1], right)
        else:
            result.append([left, right])
    return result
''',
"mutations":[
("rules","if start > stop:","if start >= stop:"),
("rules","left = max(start, policy[\"low\"])","left = start"),
("rules","right = min(stop, policy[\"high\"])","right = stop"),
("rules","if left <= right:","if left < right:"),
("main","in sorted(valid):","in valid:"),
("main","left <= result[-1][1]","left < result[-1][1]"),
("main","max(result[-1][1], right)","right"),
],
"policies":[{"low":-3,"high":8,"join_gap":0},{"low":0,"high":11,"join_gap":1},{"low":-8,"high":4,"join_gap":2}],
},
"rating": {
"description": """Bill a list of integer usage readings. Ignore negative entries. Ignore the first free readings
in the list after filtering. For each remaining value charge ceil(reading/block) * cents, adding the base fee
exactly once if at least one billable reading remains (a zero reading still counts). Cap the grand total at
cap. Also return the list of individual rounded block counts in the input order. Read config/policy.json
on every solve call. Return [grand_total, counts].""",
"rules": '''def blocks(value, width):
    return (value + width - 1) // width

def charge(counts, policy):
    if not counts:
        return 0
    subtotal = sum(counts) * policy["cents"] + policy["base"]
    return min(subtotal, policy["cap"])
''',
"main": '''from src.rules import blocks, charge

def solve(readings):
    policy = read_policy()
    valid = [value for value in readings if value >= 0]
    billable = valid[policy["free"]:]
    counts = [blocks(x, policy["block"]) for x in billable]
    return [charge(counts, policy), counts]
''',
"mutations":[
("rules","(value + width - 1) // width","value // width"),
("rules","if not counts:","if not any(counts):"),
("rules","sum(counts) * policy","len(counts) * policy"),
("rules","+ policy[\"base\"]","+ policy[\"base\"] * len(counts)"),
("rules","min(subtotal, policy[\"cap\"])","subtotal"),
("main","if value >= 0","if value > 0"),
("main","valid[policy[\"free\"]:]","valid[:policy[\"free\"]]"),
],
"policies":[{"free":1,"block":4,"cents":7,"base":3,"cap":32},{"free":2,"block":3,"cents":5,"base":1,"cap":27},{"free":0,"block":5,"cents":3,"base":6,"cap":39}],
},
"queues": {
"description": """Maintain a FIFO queue for each named lane. Items are strings. For [push,lane,item], append to the
lane only if it is not already in that lane and the capacity limit is not reached. For [pop,lane,unused], drop
the oldest item if it exists. For [clear,lane,unused], empty only that lane. After each event emit a snapshot of
the named lane in queue order. Snapshots must be independent; a new solve call starts with no queues. Read the
capacity from config/policy.json every call.""",
"rules": '''def apply(queue, op, value, capacity):
    if op == "push":
        if value not in queue and len(queue) < capacity:
            queue.append(value)
    elif op == "pop":
        if queue:
            queue.pop(0)
    else:
        queue.clear()
''',
"main": '''from src.rules import apply

def solve(events):
    policy = read_policy()
    lanes = {}
    history = []
    for op, lane, value in events:
        queue = lanes.setdefault(lane, [])
        apply(queue, op, value, policy["capacity"])
        history.append(list(queue))
    return history
''',
"mutations":[
("rules","value not in queue and len(queue) < capacity","len(queue) < capacity"),
("rules","< capacity:","<= capacity:"),
("rules","queue.append(value)","queue.insert(0, value)"),
("rules","queue.pop(0)","queue.pop()"),
("rules","queue.clear()","queue[:] = queue[1:]"),
("main","lanes.setdefault(lane, [])","lanes.setdefault('all', [])"),
("main","history.append(list(queue))","history.append(queue)"),
],
"policies":[{"capacity":2},{"capacity":3},{"capacity":4}],
},
}
# Apply replacements in family order. Overlapping operators are excluded during construction.
POLICY_PREFIX = '''import json
from pathlib import Path

def read_policy():
    path = Path(__file__).resolve().parents[1] / "config/policy.json"
    return json.loads(path.read_text())

'''


def make_input(family, policy, rng: Random):
    if family == "ledger":
        numbers = [-2, -1, 0, 1, 2, 3, 5, 8, policy["opening"]-policy["floor"]]
        return [[rng.choice(("deposit","withdraw","withdraw","reset")), rng.choice("abc"), rng.choice(numbers)]
                for _ in range(rng.randrange(2, 13))]
    if family == "spans":
        lo,hi=policy["low"],policy["high"]
        numbers = list(range(lo-4, hi+4))
        return [[rng.choice(numbers),rng.choice(numbers)] for _ in range(rng.randrange(1, 9))]
    if family == "rating":
        w = policy["block"]
        return [rng.choice([-2,-1,0,0,0,1,w-1,w,w+1,2*w,11,34]) for _ in range(rng.randrange(1, 12))]
    ops=[("push","a"),("push","b"),("push","c"),("push","d"),("pop",""),("clear","")]
    return [[op,rng.choice("xy"),item] for op,item in (rng.choice(ops) for _ in range(rng.randrange(3, 20)))]
