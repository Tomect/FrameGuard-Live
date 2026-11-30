"""Native Dock application; operational dashboard stays in the user's browser."""
import argparse
import json
import os
import subprocess
import sys
import tempfile
import urllib.request
import AppKit as A
from Foundation import NSObject, NSURL
from watchdog import ndi
from watchdog.desktop_session import DesktopSession
from watchdog.server import default_data_dir, migrate_legacy

# Finder does not inherit the interactive shell PATH. Use system network tools.
os.environ['PATH']='/usr/bin:/bin:/usr/sbin:/sbin'

def application(): return A.NSApplication.sharedApplication()

def alert(title,message):
    a=A.NSAlert.alloc().init()
    a.setMessageText_(title); a.setInformativeText_(str(message))
    a.addButtonWithTitle_('OK'); a.runModal()

def confirm(title,message):
    a=A.NSAlert.alloc().init()
    a.setAlertStyle_(A.NSAlertStyleWarning)
    a.setMessageText_(title); a.setInformativeText_(message)
    a.addButtonWithTitle_('Cancel'); a.addButtonWithTitle_('Continue')
    return a.runModal()==A.NSAlertSecondButtonReturn

def field(cls,x,y,w,h,placeholder):
    v=cls.alloc().initWithFrame_(A.NSMakeRect(x,y,w,h))
    v.setPlaceholderString_(placeholder)
    return v

class Delegate(NSObject):
    def applicationDidFinishLaunching_(self,notification):
        try:
            directory=default_data_dir(); migrate_legacy(directory)
            self.session=DesktopSession(directory)
        except Exception as exc:
            alert('FrameGuard Live could not start',exc)
            application().terminate_(None); return
        self.installMenu()
        self.window=A.NSWindow.alloc().initWithContentRect_styleMask_backing_defer_(
            A.NSMakeRect(0,0,500,230),A.NSWindowStyleMaskTitled|A.NSWindowStyleMaskClosable|A.NSWindowStyleMaskMiniaturizable,A.NSBackingStoreBuffered,False)
        self.window.setReleasedWhenClosed_(False); self.window.setTitle_('FrameGuard Live'); self.window.center()
        view=self.window.contentView()
        for text,y in [('FrameGuard Live is running',185),('Closing this window or browser does not stop monitoring.',151),('Use Quit FrameGuard Live to stop the engine.',125)]:
            line=A.NSTextField.labelWithString_(text); line.setFrame_(A.NSMakeRect(20,y,460,24)); view.addSubview_(line)
        self.status=A.NSTextField.labelWithString_('Local dashboard: '+self.session.url)
        self.status.setFrame_(A.NSMakeRect(20,95,460,24)); view.addSubview_(self.status)
        for title,selector,x,width in [('Open dashboard','openDashboard:',20,150),('Remote access…','remoteAccess:',180,145),('Quit','quitApp:',335,110)]:
            button=A.NSButton.buttonWithTitle_target_action_(title,self,selector)
            button.setFrame_(A.NSMakeRect(x,35,width,36)); view.addSubview_(button)
        self.window.makeKeyAndOrderFront_(None); application().activateIgnoringOtherApps_(True)
        self.openDashboard_(None)
    def installMenu(self):
        menu=A.NSMenu.alloc().init()
        root=A.NSMenuItem.alloc().init(); menu.addItem_(root)
        appmenu=A.NSMenu.alloc().initWithTitle_('FrameGuard Live'); root.setSubmenu_(appmenu)
        for name,action,key in [('Open Dashboard','openDashboard:','o'),('Remote Access…','remoteAccess:',''),('Quit FrameGuard Live','quitApp:','q')]:
            item=A.NSMenuItem.alloc().initWithTitle_action_keyEquivalent_(name,action,key); item.setTarget_(self); appmenu.addItem_(item)
        application().setMainMenu_(menu)
    def openDashboard_(self,sender):
        if getattr(self,'session',None):
            A.NSWorkspace.sharedWorkspace().openURL_(NSURL.URLWithString_(self.session.url))
    def applicationShouldHandleReopen_hasVisibleWindows_(self,app,visible):
        if getattr(self,'window',None): self.window.makeKeyAndOrderFront_(None)
        self.openDashboard_(None); return True
    def applicationShouldTerminateAfterLastWindowClosed_(self,app): return False
    def remoteAccess_(self,sender):
        if self.session.remote:
            if confirm('Stop remote dashboard?','Remote clients will lose access. Local monitoring and outgoing OSC continue.'):
                self.session.stop_remote(); self.status.setStringValue_('Local dashboard: '+self.session.url)
            return
        a=A.NSAlert.alloc().init(); a.setMessageText_('Enable remote dashboard')
        a.setInformativeText_('HTTP is unencrypted. Use only an isolated trusted show network. Leave both password fields blank for read-only access.')
        v=A.NSView.alloc().initWithFrame_(A.NSMakeRect(0,0,340,124))
        ip=field(A.NSTextField,0,94,340,24,'Private IPv4 of this Mac')
        pw=field(A.NSSecureTextField,0,62,340,24,'Optional operator password (12+ characters)')
        repeat=field(A.NSSecureTextField,0,30,340,24,'Confirm operator password')
        previews=A.NSButton.checkboxWithTitle_target_action_('Share enabled camera previews',None,None)
        previews.setFrame_(A.NSMakeRect(0,0,340,24))
        for item in (ip,pw,repeat,previews): v.addSubview_(item)
        a.setAccessoryView_(v); a.addButtonWithTitle_('Cancel'); a.addButtonWithTitle_('Enable')
        if a.runModal()!=A.NSAlertSecondButtonReturn: return
        try:
            password=str(pw.stringValue())
            if password!=str(repeat.stringValue()): raise ValueError('Passwords do not match')
            url=self.session.start_remote(str(ip.stringValue()).strip(),password or None,previews.state()==A.NSControlStateValueOn)
            self.status.setStringValue_('Remote dashboard: '+url)
        except Exception as exc: alert('Remote dashboard unavailable',exc)
    def quitApp_(self,sender): application().terminate_(sender)
    def applicationShouldTerminate_(self,app):
        session=getattr(self,'session',None)
        if not session: return A.NSTerminateNow
        if not confirm('Quit FrameGuard Live?','This stops all camera monitoring, incoming OSC and automatic fallback/restoration. It does not change the current QLab output.'):
            return A.NSTerminateCancel
        session.close(); self.session=None
        return A.NSTerminateNow

def self_test(require_ndi=False):
    # Explicit temporary data; no show data, remote listener or outgoing cues.
    with tempfile.TemporaryDirectory() as d:
        session=DesktopSession(d,port=0)
        try:
            with urllib.request.urlopen(session.url+'/',timeout=5) as response:
                assert b'FrameGuard Live' in response.read()
            with urllib.request.urlopen(session.url+'/api/status',timeout=5) as response:
                status=json.load(response)
                assert status['states']==[] and not status['global']['latched']
            for route in ('/branding/logo.png','/favicon.png','/apple-touch-icon.png'):
                with urllib.request.urlopen(session.url+route,timeout=5) as response:
                    assert response.headers.get_content_type()=='image/png'
                    assert response.read(8)==b'\x89PNG\r\n\x1a\n'
            with urllib.request.urlopen(session.url+'/branding/favicon-v2.ico',timeout=5) as response:
                assert response.headers.get_content_type()=='image/x-icon'
                assert response.read(6)==b'\x00\x00\x01\x00\x03\x00'
            from watchdog.alerts import SOUND
            assert SOUND.is_file()
            if require_ndi:
                assert ndi.available()
                subprocess.run([str(ndi.HELPER),'self-test'],check=True,timeout=15,capture_output=True)
        finally: session.close()

def main():
    p=argparse.ArgumentParser(); p.add_argument('--self-test',action='store_true'); p.add_argument('--require-ndi',action='store_true')
    args=p.parse_args([a for a in sys.argv[1:] if not a.startswith('-psn_')])
    if args.self_test:
        self_test(args.require_ndi); return
    app=application()
    app.setActivationPolicy_(A.NSApplicationActivationPolicyRegular)
    delegate=Delegate.alloc().init(); app.setDelegate_(delegate)
    app.run()

if __name__=='__main__': main()
