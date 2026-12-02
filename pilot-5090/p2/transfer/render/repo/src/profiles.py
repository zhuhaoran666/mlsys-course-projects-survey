from pathlib import Path
import tomllib


def read_config():
    path = Path(__file__).resolve().parents[1] / "config" / "reports.toml"
    with path.open("rb") as handle:
        return tomllib.load(handle)


def layer(profile, profiles):
    if profile not in profiles:
        raise ValueError("unknown profile: " + profile)
    selected = dict(profiles[profile])
    parent = selected.pop("extends", None)
    if parent is None:
        return selected
    if parent not in profiles:
        raise ValueError("unknown parent: " + parent)
    merged = dict(profiles[parent])
    merged.pop("extends", None)
    merged.update(selected)
    return merged


def settings(config, profile, overrides):
    active = dict(config["defaults"])
    if profile is not None:
        active.update(layer(profile, config["profiles"]))
    for key, value in overrides.items():
        if key not in active:
            raise ValueError("unknown setting: " + key)
        if value:
            active[key] = value
    if len(active["delimiter"]) != 1 or not isinstance(active["header"], bool):
        raise ValueError("invalid output format")
    return active
