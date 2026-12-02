from boundaries import rollover

def groups(events,gap):
    history,previous={},{}
    for t,person in events:
        sizes=history.setdefault(person,[])
        if rollover(previous.get(person),t,gap):
            sizes.append(0)
        sizes[-1]+=1
        previous[person]=previous.get(person,t)
    return history
