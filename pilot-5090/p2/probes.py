"""Fixed behavioral checks and six independently authored, non-course repair tasks."""
from pathlib import Path
import json
import subprocess
import sys
from textwrap import dedent, indent


def tests(module, body):
    return ("import unittest\nfrom " + module + " import solve\n\nclass BehavioralTests(unittest.TestCase):\n"
            "    def test_contract(self):\n" + indent(dedent(body).strip() + "\n", "        "))


CASES = {
    0: [([3, 1], []), ([-4, -2], [-4, -3, -2])],
    1: [([[9], 8], [[9]]), ([[0, 1, 2, 3], 2], [[0, 1], [2, 3]])],
    2: [(["b", "c", "b", "a"], ["b", "c", "a"]), ([], [])],
    3: [(" , -10, ,+12 ,0004,", [-10, 12, 4]), (" ,  , ", [])],
    4: [(["a", "b", "b", "a", "b"], {"a": 2, "b": 3}), ([], {})],
    5: [([-9, -3, 4], -3), ([0, -3, 4], 0), ([10, 0, 0], 0)],
    6: [([-4, -1], -2.5), ([], 0), ([19], 19)],
    7: [([[1, 10], [3, 4], [10, 12], [-5, -3]], [[-5, -3], [1, 12]])],
    12: [([["x", 1], ["y", 8], ["x", 0], ["x", -4]], [1, 8, 0, -4]), ([], [])],
    13: [([["add", 2], ["add", 1], ["add", 2], ["remove", 5]], [[2], [1, 2], [1, 2], [1, 2]])],
    14: [([None, 4, -1, None, None, 2], [4, 3, 2]), ([None], [])],
    15: [([["a", "done"], ["b", "done"], ["a", "pending"], ["b", "done"], ["b", "pending"]],
          [1, 2, 1, 1, 0])],
}


def public_regression(name):
    i = int(name.split("-")[-1])
    if 8 <= i <= 11:
        # The public contract explicitly says to use a numeric setting and read it on every call.
        key, original, input_value, default_result, new_result = [
            ("multiplier", 3, 9, 27, 90), ("offset", 4, 9, 13, 19),
            ("minimum", -5, -9, -5, 10), ("maximum", 6, 14, 6, 10)
        ][i - 8]
        body = f"""
        from pathlib import Path
        import json
        path = Path("config/settings.json")
        before = path.read_bytes()
        config = json.loads(before)
        self.assertEqual(config[{key!r}], {original})
        self.assertEqual(solve({input_value}), {default_result})
        try:
            config[{key!r}] = 10
            path.write_text(json.dumps(config))
            self.assertEqual(solve({input_value}), {new_result})
        finally:
            path.write_bytes(before)
        """
    else:
        body = "\n".join(f"self.assertEqual(solve({x!r}), {y!r})" for x, y in CASES[i])
        if i == 1:
            body += "\nwith self.assertRaises(ValueError): solve([[1], 0])"
        if i == 5:
            body += "\nwith self.assertRaises(ValueError): solve([1, 4, 2])"
    return tests(f"src.repair_{i:03d}", body)


# No probe or independent assertion is part of the course hidden set.
# Extra assertions below are never shown to the model or used for retries.
PROBES = [
    dict(id="probe-function-windows", description="Report all starting offsets where an exact pattern occurs in text, including overlapping matches. An empty pattern matches each insertion position, from zero through the text length.",
         src='''def solve(pair):
    text, pattern = pair
    offsets = []
    i = 0
    while i < len(text):
        j = text.find(pattern, i)
        if j < 0:
            break
        offsets.append(j)
        i = j + max(1, len(pattern))
    return offsets
''', visible=[(["aaaa", "aa"], [0, 1, 2])],
         blind=[(["", ""], [0]), (["abba", ""], [0, 1, 2, 3, 4]), (["foo", "bar"], []), (["aaabaa", "aa"], [0, 1, 4])]),
    dict(id="probe-function-wrap", description="Compute the forward elapsed ticks from start to end on a counter wrapping at modulus. Inputs are integer triples [start,end,modulus]. Require modulus>0 and both readings in [0,modulus), otherwise raise ValueError. Equal readings mean zero elapsed ticks.",
         src='''def solve(values):
    start, end, modulus = values
    if modulus <= 0:
        raise ValueError("invalid modulus")
    return abs(end - start)
''', visible=[([9, 2, 10], 3), ([2, 7, 10], 5)],
         blind=[([4, 4, 5], 0), ([6, 0, 7], 1), ([0, 0, 1], 0)],
         raises=[([-1, 0, 10], "ValueError"), ([0, 3, 3], "ValueError"), ([0, 0, 0], "ValueError")]),
    dict(id="probe-config-tiers", description="Read config/rates.json on every call. Values are integer percentages keyed by tier. Return the requested tier's percentage, or the default if missing. A configured zero is meaningful.",
         src='''import json
from pathlib import Path

def solve(tier):
    path = Path(__file__).resolve().parents[1] / "config/rates.json"
    rules = json.loads(path.read_text())
    return rules["tiers"].get(tier) or rules["default"]
''', config={"rates.json": {"tiers": {"student": 0, "pro": 15}, "default": 5}}, visible=[("student", 0), ("missing", 5)],
         blind=[("pro", 15)], extra='''from pathlib import Path
p = Path("config/rates.json")
before = p.read_bytes()
try:
    p.write_text('{"tiers":{"x":0,"pro":17},"default":-2}')
    self.assertEqual(solve("x"), 0)
    self.assertEqual(solve("pro"), 17)
    self.assertEqual(solve("other"), -2)
finally:
    p.write_bytes(before)'''),
    dict(id="probe-config-layer", description="Merge config/defaults.json with the supplied mapping recursively at dictionary values. New keys are retained. All other supplied values, including False, zero, empty lists and null, replace the default. Neither input is modified.",
         src='''import json
from pathlib import Path

def merge(base, changes):
    out = base.copy()
    for key, value in changes.items():
        if value:
            out[key] = value
    return out

def solve(changes):
    path = Path(__file__).resolve().parents[1] / "config/defaults.json"
    return merge(json.loads(path.read_text()), changes)
''', config={"defaults.json": {"ui": {"zoom": 2, "show": True}, "n": 7}},
         visible=[({"ui": {"zoom": 0}}, {"ui": {"zoom": 0, "show": True}, "n": 7})],
         blind=[({"ui": None, "n": [], "new": {"v": False}}, {"ui": None, "n": [], "new": {"v": False}}),
                ({"ui": {"show": False}, "n": 0}, {"ui": {"zoom": 2, "show": False}, "n": 0})]),
    dict(id="probe-state-batches", description="Each input event is [session,value]. Emit the updated running balance of its session, starting at zero for each new session and for each solve invocation. None resets that session alone to zero and emits zero.",
         src='''from src.state import update

def solve(events):
    balances = {}
    return [update(balances, session, value) for session, value in events]
''', supporting={"src/state.py": '''def update(balances, session, value):
    if value is None:
        balances.clear()
        return 0
    balances[session] = balances.get(session, 0) + value
    return balances[session]
'''}, visible=[([["a", 3], ["b", 2], ["a", None], ["b", 4]], [3, 2, 0, 6])],
         blind=[([["a", 4], ["a", None], ["a", 1], ["b", None], ["a", -2]], [4, 0, 1, 0, -1]), ([["a", 1]], [1])]),
    dict(id="probe-state-undo", description="For each event emit the current stack as a distinct snapshot. An event ['push', value] pushes value; ['pop'] removes the newest element if present; ['clear'] empties it. Empty pops do nothing. Each solve call starts empty.",
         src='''def step(stack, event):
    if event[0] == "push":
        stack.append(event[1])
    elif event[0] == "clear":
        stack.clear()
    else:
        stack.pop()

def solve(events):
    stack, history = [], []
    for event in events:
        step(stack, event)
        history.append(stack)
    return history
''', visible=[([["push", 1], ["push", 2]], [[1], [1, 2]])],
         blind=[([["pop"], ["push", 0], ["clear"], ["pop"]], [[], [0], [], []]),
                ([["push", -1], ["pop"], ["push", 3]], [[-1], [], [3]])]),
]


def checks(pairs):
    return "\n".join(f"self.assertEqual(solve({arg!r}), {want!r})" for arg, want in pairs)


def build_probes(base):
    for spec in PROBES:
        task = base / spec["id"]
        repo = task / "repo"
        (repo / "src").mkdir(parents=True)
        (repo / "src/__init__.py").touch()
        (repo / "tests").mkdir()
        editable = {"src/entry.py": spec["src"], **spec.get("supporting", {})}
        for name, config in spec.get("config", {}).items():
            editable["config/" + name] = json.dumps(config, indent=2) + "\n"
        for name, source in editable.items():
            (repo / name).parent.mkdir(parents=True, exist_ok=True)
            (repo / name).write_text(source)
        (task / "task.json").write_text(json.dumps({"id": spec["id"], "description": spec["description"],
                                                    "editable_paths": list(editable)}))
        (repo / "tests/test_visible.py").write_text(tests("src.entry", checks(spec["visible"])))
        failed = subprocess.run([sys.executable, "-m", "unittest", "discover", "-s", "tests", "-v"],
                                cwd=repo, text=True, capture_output=True)
        if failed.returncode == 0 or "FAILED" not in failed.stderr:
            raise ValueError("Bad probe fixture: " + task.name)
        (task / "initial_failure.log").write_text(failed.stderr)
        independent = checks(spec["blind"])
        for arg, error in spec.get("raises", []):
            independent += f"\nwith self.assertRaises({error}): solve({arg!r})"
        independent += "\n" + spec.get("extra", "")
        yield task, tests("src.entry", independent)
