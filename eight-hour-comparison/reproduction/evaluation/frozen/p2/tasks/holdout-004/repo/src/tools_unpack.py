def unpack(text):
    out = []
    for segment in text.split(','):
        segment = segment.strip()
        if not segment:
            continue
        pieces = segment.split('-')
        first = int(pieces[0])
        last = int(pieces[-1])
        step = 1 if last >= first else -1
        for label in range(first, last+1, step):
            if label not in out:
                out.append(label)
    return out
