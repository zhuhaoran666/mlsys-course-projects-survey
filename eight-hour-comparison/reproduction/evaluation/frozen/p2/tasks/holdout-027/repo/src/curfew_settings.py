import tomllib
from pathlib import Path
DEFAULT_PATH = Path(__file__).resolve().parents[1]/'config/settings.toml'


def curfew(request,config_path=DEFAULT_PATH):
    settings=tomllib.loads(config_path.read_text())
    return lookup(settings,request)


def lookup(settings, request):
    day,hour = request
    if day not in settings['windows']:
        return False
    start,end = settings['windows'][day]
    if start > end:
        return hour >= start and hour < end
    return start <= hour < end
