def layouts(words, width):
    out = []
    current = ""
    for word in words:
        if current and len(current) + len(word) > width:
            out.append(current)
            current = ""
        current = current + " " + word if current else word
    if current:
        out.append(current)
    return out
