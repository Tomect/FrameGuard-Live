"""Desktop lifecycle, independent of Cocoa; uses existing local/remote servers."""
import ipaddress
import threading
from .controller import Controller
from .incoming import OSCService
from .instance import InstanceLock
from .remote import RemoteAccess
from .server import make_server, local_dashboard_url

class DesktopSession:
    def __init__(self,directory,port=8080,controller_factory=Controller):
        self.lock=InstanceLock(directory).acquire()
        self.controller=None; self.incoming=None; self.server=None; self.remote=None
        try:
            self.controller=controller_factory(directory)
            self.incoming=OSCService(self.controller)
            self.controller.incoming_service=self.incoming
            self.server=make_server(self.controller,port)
            self.thread=threading.Thread(target=self.server.serve_forever,daemon=True,name='desktop-http')
            self.thread.start()
            self.url=f'http://127.0.0.1:{self.server.server_port}'
        except BaseException:
            if self.server: self.server.server_close()
            if self.incoming: self.incoming.close()
            if self.controller: self.controller.close()
            self.lock.close()
            raise
    def browser_url(self):
        return local_dashboard_url(self.server)
    def start_remote(self,ip,password=None,previews=False):
        if self.remote: raise ValueError('Stop the existing remote dashboard first')
        address=ipaddress.IPv4Address(ip)
        if not any(address in ipaddress.IPv4Network(n) for n in ('10.0.0.0/8','172.16.0.0/12','192.168.0.0/16')):
            raise ValueError('Enter a specific private IPv4 address of this Mac')
        if password is not None and not 12<=len(password)<=256: raise ValueError('Password must contain 12–256 characters')
        if type(previews) is not bool: raise ValueError('Invalid preview setting')
        self.remote=make_server(self.controller,self.server.server_port,str(address),RemoteAccess(password,previews))
        url=f'http://{address}:{self.server.server_port}'
        with self.controller.lock:
            self.controller.remote_info={'url':url,'control':password is not None,'previews':previews}
        threading.Thread(target=self.remote.serve_forever,daemon=True,name='desktop-remote').start()
        return url
    def stop_remote(self):
        if self.remote:
            self.remote.shutdown()
            self.remote.server_close()
            self.remote=None
            with self.controller.lock: self.controller.remote_info={}
    def close(self):
        try:
            self.stop_remote()
            if self.server:
                self.server.shutdown(); self.server.server_close(); self.server=None
            if self.incoming: self.incoming.close(); self.incoming=None
            if self.controller: self.controller.close(); self.controller=None
        finally: self.lock.close()
