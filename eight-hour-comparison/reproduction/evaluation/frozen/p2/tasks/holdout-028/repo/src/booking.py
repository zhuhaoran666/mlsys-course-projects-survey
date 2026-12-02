from expiry_clock import active, until

def leases(events):
    slots,results = {},[]
    for t,key,duration in events:
        previous=slots.get(key)
        if previous is not None and active(previous,t):
            results.append(False)
            continue
        slots[key] = until(t,duration)
        results.append(True)
    return results
