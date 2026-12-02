import unicodedata

def _label(text):
    return unicodedata.normalize('NFKC',text).lower()

def match_label(options, query):
    key = _label(query)
    for choice in options:
        if _label(choice) == key:
            return choice
    return None
