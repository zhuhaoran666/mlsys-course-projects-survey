import json
from pathlib import Path
DEFAULT_PATH = Path(__file__).resolve().parents[1]/'config/settings.json'


def blueprint(request,config_path=DEFAULT_PATH):
    settings=json.loads(config_path.read_text())
    return lookup(settings,request)


def lookup(settings, request):
    key, values = request
    context = dict(values)
    context.update(settings['defaults'])
    return settings['templates'][key].format_map(context)
