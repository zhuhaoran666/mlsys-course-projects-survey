class Frames:
    def __init__(self):
        self.stack=[]

    def open(self,book):
        self.stack.append(book.checkpoint())

    def keep(self):
        if self.stack:
            self.stack.pop()

    def revert(self,book):
        if self.stack:
            book.restore(self.stack.pop())
