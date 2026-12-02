from teamwalk import members

def roster(teams, root):
    output=[]
    for person in members(teams,root,set()):
        if person not in output:
            output.append(person)
    return output
