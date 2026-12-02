def chronology(reading):
    return reading.rev,reading.at

def keep_newer(index,reading):
    prev=index.get(reading.station)
    if prev is not None and chronology(reading)<=chronology(prev):
        return
    index[reading.station]=reading
