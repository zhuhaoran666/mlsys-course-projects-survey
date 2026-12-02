import tomllib
from pathlib import Path
DEFAULT_PATH = Path(__file__).resolve().parents[1]/'config/settings.toml'


def interval(request,config_path=DEFAULT_PATH):
    settings=tomllib.loads(config_path.read_text())
    return lookup(settings,request)


def lookup(settings, name):
    raw = settings['timeouts'].get(name,settings['fallback'])
    for suffix, multiplier in [('s',1000),('ms',1),('m',60000)]:
        if raw.endswith(suffix):
            return int(raw[:-len(suffix)]) * multiplier
    raise ValueError(raw)
