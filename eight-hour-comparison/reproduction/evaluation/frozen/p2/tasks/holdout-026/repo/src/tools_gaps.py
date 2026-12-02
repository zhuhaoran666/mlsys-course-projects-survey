def gaps(start, stop, busy):
    cursor = start
    out = []
    for a,b in sorted(busy):
        a,b = max(a,start),min(b,stop)
        if b <= a:
            continue
        if a > cursor:
            out.append((cursor,a))
        cursor = b
    if cursor < stop:
        out.append((cursor,stop))
    return out
