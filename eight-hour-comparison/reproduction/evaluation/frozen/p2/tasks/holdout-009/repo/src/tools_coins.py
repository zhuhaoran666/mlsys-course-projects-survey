def coins(cents, weights):
    if not weights:
        return []
    total = sum(weights)
    base = [w * cents // total for w in weights]
    ranks = sorted(range(len(weights)), key=lambda i: (-weights[i], i))
    for i in ranks[:cents - sum(base)]:
        base[i] += 1
    return base
