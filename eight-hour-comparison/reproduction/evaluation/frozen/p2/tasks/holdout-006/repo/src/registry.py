class Archive:
    def __init__(self):
        self.revisions={}
        self.destinations={}

    def update(self,key,seq,address):
        if key in self.revisions and seq<=self.revisions[key]:
            return
        if address is None:
            self.destinations.pop(key,None)
        else:
            self.destinations[key]=address
        if address is not None:
            self.revisions[key]=seq

    def live(self):
        return dict(self.destinations)
