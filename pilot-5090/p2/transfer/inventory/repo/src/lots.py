def receive(warehouse, item, batch, units):
    if not isinstance(units, int) or units <= 0:
        raise ValueError("positive integer quantity required")
    warehouse.setdefault(item, []).append([batch, units])


def take(warehouse, item, units):
    if not isinstance(units, int) or units <= 0:
        raise ValueError("positive integer quantity required")
    queue = warehouse.setdefault(item, [])
    remaining = units
    removed = []
    while queue and remaining:
        batch, count = queue[0]
        n = min(count, remaining)
        removed.append([item, batch, n])
        remaining -= n
        if n == count:
            queue.pop(0)
        else:
            queue[0][1] -= n
    if remaining:
        return None
    return removed


def snapshot(warehouse):
    return {item: [[batch, units] for batch, units in queue]
            for item, queue in warehouse.items() if queue}
