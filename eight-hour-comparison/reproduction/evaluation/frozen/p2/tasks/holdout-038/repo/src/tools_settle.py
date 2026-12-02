from decimal import Decimal, ROUND_HALF_UP

def settle(values):
    total = 0
    for text in values:
        cents = (Decimal(float(text)) * 100).quantize(Decimal('1'), rounding=ROUND_HALF_UP)
        total += int(cents)
    return total
