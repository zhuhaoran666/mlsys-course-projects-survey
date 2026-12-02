from loan_index import open_loan, close_loan

def lending(events):
    book_by_reader = {}
    for action,who,title in events:
        shelf = book_by_reader.setdefault(who,[])
        if action == 'take':
            open_loan(shelf,title)
        else:
            close_loan(shelf,title)
    return {k:len(v) for k,v in book_by_reader.items()}
