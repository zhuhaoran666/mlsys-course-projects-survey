from bisect import bisect_left

def bracket(points, x):
    keys = [k for k,v in points]
    i = bisect_left(keys,x)
    if i == 0:
        return points[0][1]
    if i == len(keys):
        return points[-1][1]
    a,va = points[i-1]
    b,vb = points[i]
    return va + (vb-va) * x / (b-a)
