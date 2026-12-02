def page_counts(rows):
    counts={}
    for key,success in rows:
        ok,n=counts.get(key,(0,0))
        counts[key]=(ok+int(bool(success)),n+1)
    return counts

def accumulate(total,delta):
    for key,(ok,n) in delta.items():
        old_ok,old_n=total.get(key,(0,0))
        total[key]=(ok,n)
