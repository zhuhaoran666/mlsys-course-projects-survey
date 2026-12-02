def update(draft,op,section,note):
    notes = draft.setdefault(section,[])
    if op=='add':
        notes.append(note)
    elif note in notes:
        notes.remove(note)

def freeze(draft):
    return dict(draft)
