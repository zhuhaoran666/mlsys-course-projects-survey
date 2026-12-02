from branches import History

def revise(events):
    histories={}
    output=[]
    for event in events:
        op,name,*args=event
        history=histories.setdefault(name,History())
        if op=='edit':
            history.write(args[0])
        elif op=='undo':
            history.undo()
        elif op=='redo':
            history.redo()
        elif op=='read':
            output.append(history.current())
    return output
