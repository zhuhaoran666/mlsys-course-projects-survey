from fragments import fold

def reading(lines):
    blocks,current=[],[]
    for line in lines:
        if line.strip():
            current.append(line.strip())
        elif current:
            blocks.append(fold(current))
            current=[]
    if current:
        blocks.append(fold(current))
    return blocks
