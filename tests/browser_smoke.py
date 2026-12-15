"""Optional development browser test: requires Playwright and Chromium."""
import tempfile, threading, os
from playwright.sync_api import sync_playwright, expect
from watchdog.controller import Controller
from watchdog.server import make_server, local_dashboard_url

def run():
    with tempfile.TemporaryDirectory() as d:
        sent=[]; c=Controller(d,probe=lambda ip:True,sender=lambda *a:sent.append(a)); s=make_server(c,0)
        threading.Thread(target=s.serve_forever,daemon=True).start()
        try:
            with sync_playwright() as p:
                kw={'executable_path':os.environ['CHROMIUM_PATH']} if 'CHROMIUM_PATH' in os.environ else {}
                browser=p.chromium.launch(headless=True,args=['--no-sandbox'],**kw); page=browser.new_page(); errors=[];page.on('pageerror',lambda e:errors.append(str(e)));page.on('dialog',lambda d:d.accept())
                page.goto(f'http://127.0.0.1:{s.server_port}');expect(page.locator('#offline')).to_contain_text('Local session unavailable');page.goto(local_dashboard_url(s));expect(page.get_by_text('Engine online')).to_be_visible();expect(page).to_have_url(f'http://127.0.0.1:{s.server_port}/');expect(page.locator('.brand-logo')).to_be_visible();page.wait_for_function("document.querySelector('.brand-logo').complete && document.querySelector('.brand-logo').naturalWidth > 0");page.get_by_role('button',name='+ Add camera').click();page.locator('#name').fill('Test camera');page.locator('#method').select_option('ip');page.locator('#ip').fill('192.168.1.101');page.locator('#failure').fill('/fail');page.locator('#restore').fill('/restore');page.get_by_role('button',name='Save camera').click();expect(page.locator('.strip')).to_contain_text('Healthy',timeout=5000);page.get_by_role('button',name='Arm continuous').click();expect(page.locator('.camera .pill')).to_have_text('ARMED');expect(page.locator('#add')).to_be_hidden();expect(page.locator('#audioMute')).to_be_visible();expect(page.locator('#audioAck')).to_be_visible();expect(page.locator('#healthDetails')).not_to_have_attribute('open','');page.get_by_role('button',name='Fail',exact=True).click();expect(page.locator('.strip')).to_contain_text('Restoration inhibited');page.get_by_role('button',name='Restore',exact=True).click();expect(page.locator('.strip')).to_contain_text('Healthy');assert [x[2] for x in sent]==['/fail','/restore'],sent;page.reload();expect(page.locator('.camera .pill')).to_have_text('ARMED');page.get_by_role('button',name='Disarm actions').click();expect(page.locator('.camera .pill')).to_have_text('DISARMED');expect(page.locator('#add')).to_be_visible();assert not errors,errors;browser.close();print('Browser smoke test PASS')
        finally:s.shutdown();s.server_close();c.close()
if __name__=='__main__':run()
