import json
from pathlib import Path
DEFAULT_PATH = Path(__file__).resolve().parents[1]/'config/settings.json'


def allow_day(request,config_path=DEFAULT_PATH):
    settings=json.loads(config_path.read_text())
    return lookup(settings,request)


def lookup(settings, weekday):
    names = ['mon','tue','wed','thu','fri','sat','sun']
    allowed = {word.lower() for word in settings['days']}
    return names[weekday] in allowed
