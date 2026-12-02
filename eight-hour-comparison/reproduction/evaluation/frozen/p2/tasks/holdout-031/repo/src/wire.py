from framebuf import Decoder

def packets(hex_chunks):
    decoder=Decoder()
    data=[]
    for chunk in hex_chunks:
        data.extend(decoder.feed(bytes.fromhex(chunk)))
    return [body.hex() for body in data]
