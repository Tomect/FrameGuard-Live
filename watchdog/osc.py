import socket, struct, math

def string(value):
    b = value.encode('utf-8') + b'\0'
    return b + b'\0' * (-len(b) % 4)

def packet(address, args=()):
    if not isinstance(address,str) or not address.startswith('/') or any(c.isspace() or c=='\0' for c in address):
        raise ValueError('OSC address must begin with / and contain no whitespace')
    tags, body = ',', b''
    for arg in args:
        if isinstance(arg,bool): tags += 'T' if arg else 'F'
        elif isinstance(arg,int):
            if not -(2**31) <= arg < 2**31: raise ValueError('OSC integer out of range')
            tags += 'i'; body += struct.pack('>i',arg)
        elif isinstance(arg,float):
            if not math.isfinite(arg) or abs(arg)>3.4028234e38: raise ValueError('Invalid OSC float')
            tags += 'f'; body += struct.pack('>f',arg)
        elif isinstance(arg,str) and '\0' not in arg: tags += 's'; body += string(arg)
        else: raise ValueError('Unsupported OSC argument type')
    return string(address)+string(tags)+body

def send(host,port,address,args=()):
    data=packet(address,args)
    with socket.socket(socket.AF_INET,socket.SOCK_DGRAM) as sock: sock.sendto(data,(host,port))
