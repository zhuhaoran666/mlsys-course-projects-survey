from collections import deque

def window_max(values, width):
    q, result = deque(), []
    for i,v in enumerate(values):
        while q and q[0] < i-width:
            q.popleft()
        while q and values[q[-1]] <= v:
            q.pop()
        q.append(i)
        if i+1 >= width:
            result.append(values[q[0]])
    return result
