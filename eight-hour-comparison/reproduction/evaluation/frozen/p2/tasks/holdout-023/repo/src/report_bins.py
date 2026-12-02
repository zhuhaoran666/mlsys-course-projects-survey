def export(book):
    return {
        bin:book.counts[bin]
        for bin in sorted(book.counts)
        if book.counts[bin]!=0
    }
