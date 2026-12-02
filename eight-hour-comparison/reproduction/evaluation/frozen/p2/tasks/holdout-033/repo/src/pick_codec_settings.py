import tomllib
from pathlib import Path
DEFAULT_PATH = Path(__file__).resolve().parents[1]/'config/settings.toml'


def pick_codec(request,config_path=DEFAULT_PATH):
    settings=tomllib.loads(config_path.read_text())
    return lookup(settings,request)


def lookup(settings, installed):
    lookup = {item.casefold(): item for item in installed}
    for item in installed:
        key = item.casefold()
        if key in lookup:
            return lookup[key]
    return None
