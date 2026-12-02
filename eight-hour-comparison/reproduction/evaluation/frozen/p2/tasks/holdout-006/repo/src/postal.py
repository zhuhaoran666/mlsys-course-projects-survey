from registry import Archive
from notices import unpack

def mailbag(events):
    registry=Archive()
    for record in events:
        key,seq,address=unpack(record)
        registry.update(key,seq,address)
    return registry.live()
