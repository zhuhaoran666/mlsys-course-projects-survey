import calendar
from datetime import date

def month_step(text, months):
    date0 = date.fromisoformat(text)
    y, m0 = divmod(date0.year * 12 + date0.month - 1 + months, 12)
    m = m0 + 1
    last = calendar.monthrange(date0.year, m)[1]
    return date(y,m,min(date0.day,last)).isoformat()
