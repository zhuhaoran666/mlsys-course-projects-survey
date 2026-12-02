def rollup(readings):
    totals, prev = {}, {}
    for meter, reading in readings:
        if meter not in prev:
            totals[meter] = 0
        else:
            old = prev[meter]
            totals[meter] += max(0, reading-old)
        prev[meter] = reading
    return totals
