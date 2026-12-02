def records(events):
    best = {}
    for key, when, payload in events:
        if key not in best or when >= best[key][0]:
            best[key] = (when,payload)
    return [v[1] for v in best.values()]
