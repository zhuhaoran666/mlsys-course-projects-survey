def rows_for_export(index):
    pairs=[]
    for station in sorted(index):
        pairs.append([station,index[station].value])
    return pairs
