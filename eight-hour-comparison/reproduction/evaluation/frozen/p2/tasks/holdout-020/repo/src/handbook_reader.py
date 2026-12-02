from grammar import classify

def handbook(lines):
    active=''
    result={}
    for raw in lines:
        row=classify(raw)
        if row is None:
            continue
        typ,*args=row
        if typ=='section':
            active=args[0]
        else:
            key,value=args
            result.setdefault(active,{})[key]=value
    return result
