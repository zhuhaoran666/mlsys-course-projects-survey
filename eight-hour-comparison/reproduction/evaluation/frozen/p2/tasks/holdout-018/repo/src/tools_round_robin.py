def round_robin(queues):
    streams = [iter(q) for q in queues]
    out = []
    while streams:
        remaining = []
        for s in streams:
            try:
                item = next(s)
            except StopIteration:
                break
            out.append(item)
            remaining.append(s)
        streams = remaining
    return out
