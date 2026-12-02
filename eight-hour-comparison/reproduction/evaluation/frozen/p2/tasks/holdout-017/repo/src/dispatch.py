from cart import Queue

def batches(events,limit):
    q=Queue(limit)
    result=[]
    for value in events:
        if value is None:
            q.flush(result)
        else:
            q.add(value,result)
    q.flush(result)
    return result
