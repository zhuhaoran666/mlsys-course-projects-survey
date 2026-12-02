def route(deps):
    deps = {k:set(v) for k,v in deps.items()}
    for child in set().union(*deps.values()) if deps else []:
        deps.setdefault(child,set())
    result = []
    while deps:
        ready = sorted(k for k,v in deps.items() if not v)
        if not ready:
            return None
        chosen = ready[-1]
        result.append(chosen)
        del deps[chosen]
        for v in deps.values():
            v.discard(chosen)
    return result
