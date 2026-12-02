from journal_events import parse
from journal_state import Book
from savepoints import Frames
from report_bins import export

def bookkeeping(commands):
    book=Book()
    frames=Frames()
    views=[]
    for raw in commands:
        event=parse(raw)
        if event.op=="add":
            book.apply(event.key,event.bin,event.units)
        elif event.op=="open":
            frames.open(book)
        elif event.op=="keep":
            frames.keep()
        elif event.op=="revert":
            frames.revert(book)
        elif event.op=="view":
            views.append(export(book))
    return views
