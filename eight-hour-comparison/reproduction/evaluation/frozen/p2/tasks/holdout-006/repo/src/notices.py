def unpack(record):
    kind,key,seq,*details=record
    address=details[0] if kind=='send' else None
    return key,seq,address
