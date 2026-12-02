def classify(raw):
    s=raw.strip()
    if not s or s.startswith('#'):
        return None
    if s.startswith('[') and s.endswith(']'):
        return 'section',s[1:-1].strip()
    key,value=s.split('=')
    return 'item',key.strip(),value.strip()
