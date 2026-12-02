import tomllib
from pathlib import Path
DEFAULT_PATH = Path(__file__).resolve().parents[1]/'config/settings.toml'


def ceilings(request,config_path=DEFAULT_PATH):
    settings=tomllib.loads(config_path.read_text())
    return lookup(settings,request)


def lookup(settings, week):
    options = [k for k in settings['weeks'] if int(k) <= week]
    if not options:
        return settings['default']
    return settings['weeks'][max(options)]
