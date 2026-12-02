class Queue:
    def __init__(self,limit):
        self.limit=limit
        self.items=[]
        self.weight=0

    def flush(self,groups):
        if self.items:
            groups.append(self.items)
        self.items=[]

    def add(self,value,groups):
        if self.items and self.weight+value>self.limit:
            self.flush(groups)
        self.items.append(value)
        self.weight+=value
