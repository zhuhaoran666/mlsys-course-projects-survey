import json
from pathlib import Path
DEFAULT_PATH = Path(__file__).resolve().parents[1]/'config/settings.json'


def ladder(request,config_path=DEFAULT_PATH):
    settings=json.loads(config_path.read_text())
    return lookup(settings,request)


def lookup(settings, quantity):
    valid = [(minimum,price) for minimum,price in settings['tiers'] if minimum <= quantity]
    return valid[-1][1]
