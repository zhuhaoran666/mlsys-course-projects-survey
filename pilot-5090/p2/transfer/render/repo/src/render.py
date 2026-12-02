import csv
import io

from src.profiles import read_config, settings


def render(columns, rows, profile=None, overrides=None):
    options = settings(read_config(), profile, overrides or {})
    if not columns:
        raise ValueError("at least one column is required")
    buffer = io.StringIO(newline="")
    writer = csv.writer(buffer, delimiter=options["delimiter"], lineterminator="\n")
    if options["header"]:
        writer.writerow(columns)
    for row in rows:
        if len(row) != len(columns):
            raise ValueError("incorrect row width")
        writer.writerow([options["missing"] if field is None else field for field in row])
    return buffer.getvalue()
