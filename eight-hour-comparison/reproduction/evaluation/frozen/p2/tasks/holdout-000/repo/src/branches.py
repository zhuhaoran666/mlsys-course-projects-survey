class History:
    def __init__(self):
        self.stack=['']
        self.pos=0

    def write(self,text):
        self.stack[self.pos+1:]
        self.stack.append(text)
        self.pos+=1

    def undo(self):
        self.pos=max(0,self.pos-1)

    def redo(self):
        self.pos=min(len(self.stack)-1,self.pos+1)

    def current(self):
        return self.stack[self.pos]
