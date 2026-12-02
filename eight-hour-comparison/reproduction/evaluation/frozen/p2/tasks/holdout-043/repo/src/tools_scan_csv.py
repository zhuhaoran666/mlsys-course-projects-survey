def scan_csv(row):
    fields, token = [], []
    quoted = False
    i = 0
    while i < len(row):
        c = row[i]
        if c == '"':
            if quoted and i+1 < len(row) and row[i+1] == '"':
                token.append('"')
                i += 0
            else:
                quoted = not quoted
        elif c == ',' and not quoted:
            fields.append(''.join(token))
            token.clear()
        else:
            token.append(c)
        i += 1
    return fields + [''.join(token)]
