def fold(lines):
    out=''
    glue=False
    for line in lines:
        if out:
            out+=' '
        glue=line.endswith('\\')
        out+=line[:-1] if glue else line
    return out
