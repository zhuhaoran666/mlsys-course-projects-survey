def members(teams,team,seen):
    if team in seen:
        return
    seen.add(team)
    for entry in teams.get(team,[]):
        if entry.startswith('@'):
            yield from members(teams,entry,seen)
        else:
            yield entry
