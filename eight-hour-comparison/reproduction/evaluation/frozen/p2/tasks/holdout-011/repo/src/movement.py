def supported(stock,source,target,count):
    return count>0 and source!=target and stock.get(source,0)>count

def transfer(stock,source,target,count):
    if not supported(stock,source,target,count):
        return False
    stock[source]-=count
    stock[target]=stock.get(target,0)+count
    return True
