import json
from pathlib import Path
DEFAULT_PATH = Path(__file__).resolve().parents[1]/'config/settings.json'


def notices(request,config_path=DEFAULT_PATH):
    settings=json.loads(config_path.read_text())
    return lookup(settings,request)


def lookup(settings, team):
    return settings['teams'].get(team) or settings['default']
