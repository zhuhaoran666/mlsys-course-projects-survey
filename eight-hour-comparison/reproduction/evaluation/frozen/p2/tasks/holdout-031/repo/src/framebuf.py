class Decoder:
    def __init__(self):
        self.pending=bytearray()

    def feed(self,data):
        self.pending = bytearray(data)
        out=[]
        while self.pending:
            count=self.pending[0]
            if len(self.pending)<count+1:
                break
            out.append(bytes(self.pending[1:count+1]))
            del self.pending[:count+1]
        return out
