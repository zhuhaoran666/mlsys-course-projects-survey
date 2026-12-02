def open_loan(shelf,title):
    shelf.append(title)

def close_loan(shelf,title):
    if title in shelf:
        shelf[:] = [x for x in shelf if x != title]
