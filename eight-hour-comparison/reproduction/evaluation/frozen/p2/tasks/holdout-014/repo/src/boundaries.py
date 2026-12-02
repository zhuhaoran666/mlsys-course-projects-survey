def rollover(previous,now,gap):
    if previous is None:
        return True
    return now-previous>gap
