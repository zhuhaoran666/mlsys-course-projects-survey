import json
from pathlib import Path
DEFAULT_PATH = Path(__file__).resolve().parents[1]/'config/settings.json'


def order_fee(request,config_path=DEFAULT_PATH):
    settings=json.loads(config_path.read_text())
    return lookup(settings,request)


def lookup(settings, request):
    option, count = request
    if count <= 0:
        return 0
    return settings['base'][option]+(count-1)*settings['per_extra']
