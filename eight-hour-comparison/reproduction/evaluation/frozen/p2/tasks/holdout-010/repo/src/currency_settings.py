import json
from pathlib import Path
DEFAULT_PATH = Path(__file__).resolve().parents[1]/'config/settings.json'


def currency(request,config_path=DEFAULT_PATH):
    settings=json.loads(config_path.read_text())
    return lookup(settings,request)


def lookup(settings, request):
    region, cents = request
    percent = settings['rates'].get(region,settings['default_percent'])
    return int(cents * percent)
