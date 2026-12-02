from outcomes import page_counts, accumulate

def summarize(pages):
    all_counts={}
    for rows in pages:
        accumulate(all_counts,page_counts(rows))
    return [(k,*v) for k,v in all_counts.items()]
