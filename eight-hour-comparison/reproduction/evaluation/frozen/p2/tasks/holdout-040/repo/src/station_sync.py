from codecs_v import parse_page
from registry_rows import keep_newer
from formats import rows_for_export

def backfill(pages):
    latest={}
    for page in pages:
        for reading in parse_page(page):
            keep_newer(latest,reading)
    return rows_for_export(latest)
