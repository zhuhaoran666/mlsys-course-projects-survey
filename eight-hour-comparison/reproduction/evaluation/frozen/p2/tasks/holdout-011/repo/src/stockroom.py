from movement import transfer

def transfers(initial, rows):
    stock = dict(initial)
    ok = []
    for source,target,count in rows:
        ok.append(transfer(stock,source,target,count))
    return ok,stock
