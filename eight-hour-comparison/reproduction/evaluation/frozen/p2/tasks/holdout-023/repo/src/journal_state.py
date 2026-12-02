class Book:
    def __init__(self):
        self.counts={}
        self.seen=set()

    def apply(self,key,bin,delta):
        if key in self.seen:
            return False
        self.seen.add(key)
        self.counts[bin]=self.counts.get(bin,0)+delta
        return True

    def checkpoint(self):
        return dict(self.counts),self.seen

    def restore(self,checkpoint):
        counts,seen=checkpoint
        self.counts=counts
        self.seen=seen
