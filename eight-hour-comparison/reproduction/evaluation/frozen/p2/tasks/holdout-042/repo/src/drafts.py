from sections import update, freeze

def snapshots(events):
    draft, saved = {}, []
    for row in events:
        if row[0] == 'save':
            saved.append(freeze(draft))
        else:
            update(draft,*row)
    return saved
