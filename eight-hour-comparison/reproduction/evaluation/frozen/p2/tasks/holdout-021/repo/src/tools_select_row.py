from bisect import bisect_right

def select_row(rows, t):
    times = [item[0] for item in rows]
    ix = bisect_right(times,t-1)-1
    if ix < 0:
        return None
    return rows[ix][1]
