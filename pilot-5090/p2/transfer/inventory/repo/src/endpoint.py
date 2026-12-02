from src.lots import receive, take, snapshot


def fulfill(warehouse, lines):
    working = dict(warehouse)
    allocations = []
    for item, units in lines:
        part = take(working, item, units)
        if part is None:
            return False, []
        allocations.extend(part)
    warehouse.clear()
    warehouse.update(working)
    return True, allocations


def apply(events):
    warehouse = {}
    history = []
    for event in events:
        kind, *args = event
        if kind == "receive":
            receive(warehouse, *args)
            ok, allocations = True, []
        elif kind == "order":
            ok, allocations = fulfill(warehouse, args[0])
        else:
            raise ValueError("unknown inventory event")
        history.append({"ok": ok, "lots": snapshot(warehouse), "used": allocations})
    return history
