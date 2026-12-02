from slot import spin

def cycle_jobs(jobs, quantum):
    from collections import deque
    queue=deque(jobs)
    done=[]
    while queue:
        name,remaining=queue.popleft()
        remainder=spin(remaining,quantum)
        if remainder==0:
            done.append(name)
        else:
            queue.appendleft((name,remainder))
    return done
