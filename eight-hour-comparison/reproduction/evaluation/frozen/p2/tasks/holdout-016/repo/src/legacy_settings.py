import json
from pathlib import Path
DEFAULT_PATH = Path(__file__).resolve().parents[1]/'config/settings.json'


def legacy(request,config_path=DEFAULT_PATH):
    settings=json.loads(config_path.read_text())
    return lookup(settings,request)


def lookup(settings, cents):
    version = settings.get('version',1)
    if version == 1:
        point = settings.get('decimal','.')
    else:
        point = settings.get('formatting',{}).get('decimal','.')
    n = abs(cents)
    return ('-' if cents < 0 else '') + str(n//100) + point + f'{n%100:02}'
