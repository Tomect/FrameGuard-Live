"""Playwright integration with isolated loopback dashboards and simulated devices."""
from contextlib import ExitStack
import os
import re
import tempfile
import threading
from unittest.mock import patch

from playwright.sync_api import expect, sync_playwright
from watchdog.alerts import Alerts
from watchdog.controller import Controller
from watchdog.remote import RemoteAccess
from watchdog.server import make_server, local_dashboard_url


def serve(stack, controller, access=None):
    server = make_server(controller, 0, remote=access)
    thread = threading.Thread(target=server.serve_forever, daemon=True)
    thread.start()
    stack.callback(server.server_close)
    stack.callback(thread.join, 2)
    stack.callback(server.shutdown)
    return server


def require(condition, message):
    if not condition:
        raise RuntimeError(message)


def button(page, label):
    return page.get_by_role('button', name=label, exact=True)


def camera_editor(page, server, sent):
    page.goto(f'http://127.0.0.1:{server.server_port}')
    expect(page.locator('#offline')).to_contain_text('Local session unavailable')
    page.goto(local_dashboard_url(server))
    expect(page.get_by_text('Engine online')).to_be_visible()
    require('#session=' not in page.url, 'Private fragment still visible')
    expect(page.locator('.brand-logo')).to_be_visible()
    page.wait_for_function("document.querySelector('.brand-logo').naturalWidth > 0")
    button(page, '+ Add camera').click()
    page.locator('#name').fill('Test camera')
    page.locator('#method').select_option('ip')
    page.locator('#ip').fill('192.0.2.101')
    page.locator('#failure').fill('/fail')
    page.locator('#restore').fill('/restore')
    button(page, 'Save camera').click()
    expect(page.locator('.strip')).to_contain_text('Healthy')
    button(page, 'Arm continuous').click()
    expect(page.locator('.camera .pill')).to_have_text('ARMED')
    expect(page.locator('#add')).to_be_hidden()
    expect(page.locator('#audioMute')).to_be_visible()
    expect(page.locator('#audioAck')).to_be_visible()
    expect(page.locator('#healthDetails')).not_to_have_attribute('open', '')
    button(page, 'Fail').click()
    expect(page.locator('.strip')).to_contain_text('Restoration inhibited')
    button(page, 'Restore').click()
    expect(page.locator('.strip')).to_contain_text('Healthy')
    require([x[2] for x in sent] == ['/fail','/restore'], 'Unexpected manual commands')
    page.reload()
    expect(page.locator('.camera .pill')).to_have_text('ARMED')
    button(page, 'Disarm actions').click()
    expect(page.locator('.camera .pill')).to_have_text('DISARMED')
    expect(page.locator('#add')).to_be_visible()


def show_workflow(page, remote, viewer, c, down, sent):
    sent.clear()
    cameras = [{'name':f'Camera {i}', 'ip':f'192.0.2.{i}', 'failure':f'/fail/{i}',
                'restore':f'/live/{i}', 'timeout':.5, 'recovery':0} for i in range(1,9)]
    c.commit({'name':'Synthetic show', 'cameras':cameras, 'audio':{'mode':'repeat'},
              'global_fallback':{'enabled':True,'count':3,'failure':'/global'}})
    expect(page.locator('.camera')).to_have_count(8)
    expect(page.locator('.camera .green')).to_have_count(8)
    button(page, 'Arm continuous').click()
    expect(page.locator('body')).to_have_class(re.compile(r'\boverview\b'))
    down.update(['192.0.2.2','192.0.2.7'])
    expect(page.locator('.camera .red')).to_have_count(2)
    expect(page.locator('#audioAck')).to_have_text('Acknowledge all (2)')
    expect(page.locator('#diagnosticDeck details[open]')).to_have_count(2)
    page.evaluate('window.scrollTo(0,0)')
    require(page.locator('#cameras [data-action=failure]').evaluate_all(
        '(buttons) => buttons.length===8 && buttons.every(b=>b.getBoundingClientRect().bottom<=innerHeight)'),
        'Eight-camera primary actions did not fit 1280x720')
    page.locator('#preflightButton').click()
    expect(page.locator('#findings')).to_contain_text('Camera 2')
    button(page, 'Close checks').click()
    button(page, 'Lock controls').click()
    expect(button(page, 'Disarm actions')).to_be_disabled()
    expect(page.locator('#audioAck')).to_be_enabled()
    button(page, 'Mark time').click()
    expect(page.locator('#events')).to_contain_text('Show marker')
    page.locator('#eventDetails summary').click()
    page.locator('#markersOnly').check()
    expect(page.locator('#eventCount')).to_have_text('1 shown')
    page.locator('#eventQuery').fill('Camera 7')
    expect(page.locator('#events')).to_contain_text('Camera 7')
    button(page, 'Unlock this tab').click()
    expect(button(page, 'Disarm actions')).to_be_enabled()
    button(page, 'Next issue · 2').click()
    second, seventh = page.locator('.camera').nth(1), page.locator('.camera').nth(6)
    expect(second).to_be_focused()
    page.keyboard.press('ArrowRight')
    expect(page.locator('.camera').nth(2)).to_be_focused()
    button(page, 'Next issue · 2').click()
    expect(seventh).to_be_focused()
    button(seventh, 'Details').click()
    expect(page.locator('#diagnosticDeck summary').nth(6)).to_be_focused()
    button(page.locator('#diagnosticDeck .detailPanel').nth(6), 'Back to camera').click()
    expect(seventh).to_be_focused()
    button(second, 'Acknowledge this alert').click()
    expect(page.locator('#audioAck')).to_have_text('Acknowledge all (1)')
    expect(seventh.locator('[data-episode]')).to_be_visible()
    expect(second.locator('.red')).to_be_visible()
    page.locator('#layout').select_option('list')
    expect(page.locator('#diagnosticDeck')).to_be_hidden()
    expect(second.locator('details')).to_have_attribute('open','')
    page.locator('#layout').select_option('overview')
    viewer.goto(f'http://127.0.0.1:{remote.server_port}')
    expect(viewer.locator('#role')).to_have_text('Read-only viewer')
    expect(viewer.locator('#cameras [data-action]')).to_have_count(0)
    expect(viewer.locator('#audioPair')).to_be_hidden()
    viewer.locator('#password').fill('rehearsal-only-password')
    button(viewer,'Sign in').click()
    expect(viewer.locator('#role')).to_have_text('Authenticated operator')
    button(viewer,'Next issue · 2').click()
    expect(viewer.locator('.camera').nth(1)).to_be_focused()
    require(viewer.evaluate('document.documentElement.scrollWidth<=innerWidth'), 'Phone overflow')
    button(viewer,'Acknowledge this alert').click()
    expect(page.locator('#audioAck')).to_be_disabled()
    button(page, 'Lock remote control').click()
    expect(viewer.locator('#role')).to_contain_text('control locked')
    expect(viewer.locator('#cameras [data-action]')).to_have_count(0)
    expect(viewer.locator('#login')).to_be_hidden()
    button(page, 'Allow sign-ins').click()
    expect(viewer.locator('#login')).to_be_visible()
    expect(viewer.locator('#role')).to_have_text('Read-only viewer')
    require(sorted(x[2] for x in sent)==['/fail/2','/fail/7'], 'Navigation or acknowledgement changed output')
    page.route('**/api/status', lambda route: route.abort())
    expect(page.locator('#offline')).to_be_visible()
    expect(button(second,'Restore')).to_be_disabled()
    expect(page.locator('#audioMute')).to_be_disabled()
    page.unroute('**/api/status')
    expect(page.locator('#offline')).to_be_hidden()
    down.clear()
    expect(page.locator('.camera .red')).to_have_count(0)
    require(sorted(x[2] for x in sent)==['/fail/2','/fail/7','/live/2','/live/7'], 'Automatic recovery mismatch')


def run():
    with ExitStack() as stack:
        stack.enter_context(patch.object(Alerts,'_run',lambda a:a.stop.wait()))
        down, sent, errors = set(), [], []
        directory = stack.enter_context(tempfile.TemporaryDirectory())
        c = Controller(directory, probe=lambda ip:ip not in down, sender=lambda *a:sent.append(a))
        stack.callback(c.close)
        server = serve(stack, c)
        remote = serve(stack, c, RemoteAccess('rehearsal-only-password'))
        playwright = stack.enter_context(sync_playwright())
        launch = {'executable_path':os.environ['CHROMIUM_PATH']} if 'CHROMIUM_PATH' in os.environ else {}
        browser = playwright.chromium.launch(headless=True, **launch)
        stack.callback(browser.close)
        page = browser.new_page(viewport={'width':1280,'height':720})
        viewer = browser.new_page(viewport={'width':375,'height':812})
        for window in (page,viewer):
            window.set_default_timeout(6000)
            window.on('pageerror', lambda error:errors.append(str(error)))
            window.on('dialog',lambda dialog:dialog.accept())
        camera_editor(page,server,sent)
        show_workflow(page,remote,viewer,c,down,sent)
        require(not errors, f'Browser script errors: {errors}')
        print('Browser smoke test PASS')


if __name__=='__main__':
    run()
