from dataclasses import dataclass

@dataclass(frozen=True)
class Event:
    op: str
    key: str = ""
    bin: str = ""
    units: int = 0

def parse(raw):
    op=raw[0]
    if op=="add":
        if len(raw)!=4 or not isinstance(raw[3],int):
            raise ValueError("bad stock entry")
        return Event(op,raw[1],raw[2],raw[3])
    if op not in {"open","revert","keep","view"}:
        raise ValueError("unknown journal operation")
    return Event(op)
