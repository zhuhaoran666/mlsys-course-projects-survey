def spin(remaining,quantum):
    if remaining <= 0:
        return 0
    return max(0,remaining-quantum)
