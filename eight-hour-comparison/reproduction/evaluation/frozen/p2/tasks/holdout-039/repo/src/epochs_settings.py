import json
from pathlib import Path
DEFAULT_PATH = Path(__file__).resolve().parents[1]/'config/settings.json'


def epochs(request,config_path=DEFAULT_PATH):
    settings=json.loads(config_path.read_text())
    return lookup(settings,request)


def lookup(settings, hour):
    options = [(a,k) for k,a in settings['timings'].items() if a<=hour]
    return max(options)[1]
