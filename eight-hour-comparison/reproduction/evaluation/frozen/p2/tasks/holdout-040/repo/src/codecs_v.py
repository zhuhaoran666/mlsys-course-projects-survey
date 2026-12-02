from dataclasses import dataclass

@dataclass(frozen=True)
class Reading:
    station:str
    at:int
    rev:int
    value:int

def v1(raw):
    return Reading(
        raw['name'].strip().casefold(),
        int(raw['when']),
        int(raw.get('rev',0)),
        raw['amount'],
    )

def v2(raw):
    moment=raw['clock']
    sample=raw['measurement']
    return Reading(
        raw['station'].strip().casefold(),
        int(moment['at']),
        int(moment.get('revision',0)),
        sample['value'],
    )

def parse_page(page):
    ver=page['version']
    codec={1:v1,2:v2}[ver]
    for row in page['rows']:
        if row.get('active', True):
            yield codec(row)
