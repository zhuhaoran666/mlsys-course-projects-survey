"""CPU cache-only replay. Run: python3 cache_replay.py course.zip > cache_replay.json

Each run starts empty, including the first eight warmup arrivals. Read state at
arrival, count the contiguous matching full pages, and install the new prompt
before the next arrival. Only scored requests contribute to hit and input totals.
Output pages, in-flight allocations, execution time and metadata bytes are excluded.
Capacity is in input tokens. The two per-session policies each split it equally
across eight slots. The pooled tree shares that capacity across the eight roots.
"""
from argparse import ArgumentParser
from collections import Counter, defaultdict
import hashlib
import json
from pathlib import Path
from zipfile import ZipFile

PAGE = 16
SLOTS = 8
BUDGETS = (4096, 8192, 16384, 32768, None)


class LeafLRU:
    """Admit every full input page, protect ancestors, evict least-recently-used leaf."""
    def __init__(self, capacity, parents, depths):
        self.capacity = capacity
        self.parents = parents
        self.depths = depths
        self.last_access = {}
        self.children = Counter()
        self.leaves = set()

    def visit(self, path, step):
        hits = 0
        for page in path:
            if page not in self.last_access:
                break
            hits += 1
        for page in path:
            if page not in self.last_access:
                parent = self.parents[page]
                self.children[parent] += 1
                self.leaves.discard(parent)
                self.leaves.add(page)
            self.last_access[page] = step
        while self.capacity is not None and len(self.last_access) > self.capacity:
            # On a tie, prefer to keep the shallower prefix. Page index breaks residual ties.
            victim = min(self.leaves, key=lambda p: (self.last_access[p], -self.depths[p], p))
            self.leaves.remove(victim)
            del self.last_access[victim]
            parent = self.parents[victim]
            self.children[parent] -= 1
            if parent in self.last_access and self.children[parent] == 0:
                self.leaves.add(parent)
        return hits


def full_page_paths(rows):
    """Intern exact (parent, block) keys. Each session has its own root."""
    page_ids = {}
    parents, depths, paths = {}, {}, []
    for request in rows:
        ids = request['input_ids']
        parent = request['session']
        path = []
        for offset in range(0, len(ids) - PAGE + 1, PAGE):
            key = parent, tuple(ids[offset:offset + PAGE])
            if key not in page_ids:
                page = len(page_ids)
                page_ids[key] = page
                parents[page] = parent
                depths[page] = len(path) + 1
            parent = page_ids[key]
            path.append(parent)
        paths.append(path)
    return paths, parents, depths


def common_prefix(first, second):
    return next((i for i, (a, b) in enumerate(zip(first, second)) if a != b),
                min(len(first), len(second)))


def simulate(rows, budget):
    paths, parents, depths = full_page_paths(rows)
    capacity = None if budget is None else budget // PAGE
    quota = None if capacity is None else capacity // SLOTS
    latest = {}
    trees = defaultdict(lambda: LeafLRU(quota, parents, depths))
    pool = LeafLRU(capacity, parents, depths)
    total_hits = Counter()
    total_input = 0
    for step, (request, path) in enumerate(zip(rows, paths)):
        session = request['session']
        latest_hits = common_prefix(path, latest.get(session, []))
        latest[session] = path[:quota]
        hits = {'session_latest': latest_hits, 'session_tree': trees[session].visit(path, step),
                'pooled_tree': pool.visit(path, step)}
        if not request['warmup']:
            for policy, value in hits.items():
                total_hits[policy] += value * PAGE
            total_input += len(request['input_ids'])
    return {'token_budget': budget, 'scored_input_tokens': total_input,
            'scored_reused_tokens': dict(total_hits)}


if __name__ == '__main__':
    parser = ArgumentParser(description=__doc__)
    parser.add_argument('zip_path', type=Path)
    args = parser.parse_args()
    result = {'input_sha256': hashlib.sha256(args.zip_path.read_bytes()).hexdigest(),
              'page_tokens': PAGE, 'fixed_session_slots': SLOTS, 'traces': {}}
    with ZipFile(args.zip_path) as archive:
        for trace in json.loads(archive.read('p01/suite.json'))['traces']:
            rows = [json.loads(line) for line in archive.read('p01/' + trace['file']).splitlines()]
            assert len(set(row['session'] for row in rows)) == SLOTS
            assert all(row['arrival_unit'] == i for i, row in enumerate(rows))
            result['traces'][trace['id']] = [simulate(rows, budget) for budget in BUDGETS]
    print(json.dumps(result, indent=2))
