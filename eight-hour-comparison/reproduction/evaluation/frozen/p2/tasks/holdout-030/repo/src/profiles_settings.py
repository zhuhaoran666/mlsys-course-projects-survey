import json
from pathlib import Path
DEFAULT_PATH = Path(__file__).resolve().parents[1]/'config/settings.json'


def profiles(request,config_path=DEFAULT_PATH):
    settings=json.loads(config_path.read_text())
    return lookup(settings,request)


def lookup(settings, request):
    profile,section,key = request
    merged = dict(settings['base'].get(section,{}))
    override = settings['profiles'].get(profile,{}).get(section,{})
    merged = override if override else merged
    return merged.get(key)
