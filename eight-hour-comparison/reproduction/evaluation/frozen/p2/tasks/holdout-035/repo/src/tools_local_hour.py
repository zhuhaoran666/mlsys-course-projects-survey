def local_hour(minutes, offset):
    counts = {}
    for minute in minutes:
        hour = int((minute + offset) / 60) % 24
        counts[hour] = counts.get(hour,0) + 1
    return sorted(counts.items())
