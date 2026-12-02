import tomllib
from pathlib import Path
DEFAULT_PATH = Path(__file__).resolve().parents[1]/'config/settings.toml'


def aliases(request,config_path=DEFAULT_PATH):
    settings=tomllib.loads(config_path.read_text())
    return lookup(settings,request)


def lookup(settings, name):
    seen = set()
    if name in settings.get('aliases',{}):
        if name in seen:
            return None
        seen.add(name)
        name = settings['aliases'][name]
    return settings['targets'].get(name)
