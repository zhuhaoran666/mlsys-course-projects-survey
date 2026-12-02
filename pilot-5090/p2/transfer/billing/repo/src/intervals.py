MINUTES_PER_DAY = 24 * 60


def per_day(stays):
    days = {}
    for start, end in stays:
        if start < 0 or end < start:
            raise ValueError("invalid stay")
        while start < end:
            day, offset = divmod(start, MINUTES_PER_DAY)
            stop = min(end, (day + 1) * MINUTES_PER_DAY)
            days.setdefault(day, []).append((offset, offset + stop - start))
            start = stop
    return days


def merge(spans):
    output = []
    for start, end in sorted(spans):
        if not output or start > output[-1][1]:
            output.append((start, end))
        else:
            previous_start, previous_end = output[-1]
            output[-1] = (previous_start, end)
    return output
