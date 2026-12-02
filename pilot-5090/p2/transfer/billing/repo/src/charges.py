from src.intervals import per_day, merge


def daily_charge(spans, block, price, cap):
    merged = merge(spans)
    minutes = 0
    blocks = 0
    for start, end in merged:
        duration = end - start
        minutes += duration
        blocks += (duration + block - 1) // block
    return {"minutes": minutes, "blocks": blocks, "cents": min(cap, blocks * price)}


def invoice(stays, block=30, price=90, cap=600):
    if not isinstance(block, int) or block < 1:
        raise ValueError("positive block length required")
    if price < 0 or cap < 0:
        raise ValueError("negative price or cap")
    days = per_day(stays)
    rows = []
    for day in sorted(days):
        charge = daily_charge(days[day], block, price, cap)
        rows.append({"day": day, **charge})
    return {"days": rows, "total": sum(row["cents"] for row in rows)}
