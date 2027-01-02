"""Test real IndexedDB and service worker, on localhost or LP_TEST_URL (a test deployment).
Requires Playwright Chromium. Uses an isolated temporary browser profile; no existing data touched.
"""
import os, tempfile, threading, functools, shutil
from pathlib import Path
from http.server import ThreadingHTTPServer, SimpleHTTPRequestHandler
from playwright.sync_api import sync_playwright
ROOT=Path(__file__).resolve().parents[1]
server=None
url=os.environ.get('LP_TEST_URL')
if not url:
    server=ThreadingHTTPServer(('127.0.0.1',0),functools.partial(SimpleHTTPRequestHandler,directory=str(ROOT)))
    threading.Thread(target=server.serve_forever,daemon=True).start()
    url=f'http://127.0.0.1:{server.server_port}/'

def check(name,condition):
    assert condition,name
    print('PASS',name,flush=True)

try:
    with tempfile.TemporaryDirectory() as profile, sync_playwright() as p:
        options={'headless':True,'args':['--no-sandbox']}
        chrome=os.environ.get('LP_CHROMIUM')
        if chrome:options['executable_path']=chrome
        def open_browser():
            ctx=p.chromium.launch_persistent_context(profile,**options)
            page=ctx.pages[0] if ctx.pages else ctx.new_page()
            page.set_default_timeout(10000)
            return ctx,page
        ctx,page=open_browser()
        errors=[]; page.on('pageerror',lambda e:errors.append(str(e)))
        page.goto(url);page.wait_for_selector('.hero')
        check('secure context',page.evaluate('isSecureContext'))
        check('real IndexedDB API',page.evaluate('!!window.indexedDB'))
        check('empty first run',page.evaluate('LP_TEST.getState().hobbies.length')==0)
        page.locator('[data-action="hobby-new"]:visible').first.click()
        page.locator('#modal-form [name="name"]').fill('公開前テスト用の趣味')
        page.locator('#modal-form button[type=submit]').click()
        page.wait_for_function('LP_TEST.getState().hobbies.length === 1')
        check('save completed',page.evaluate('LP_TEST.flush()'))
        check('record in native IndexedDB',page.evaluate('''()=>new Promise((resolve,reject)=>{const r=indexedDB.open('life-portfolio-local',1);r.onerror=()=>reject(r.error);r.onsuccess=()=>{const d=r.result;const g=d.transaction('app').objectStore('app').get('state');g.onsuccess=()=>{const x=g.result;d.close();resolve(x?.hobbies?.[0]?.name==='公開前テスト用の趣味')};g.onerror=()=>reject(g.error)}})'''))
        page.reload();page.wait_for_selector('.hero')
        check('survives reload',page.evaluate('LP_TEST.getState().hobbies[0].name')=='公開前テスト用の趣味')
        page.evaluate('''()=>Promise.race([navigator.serviceWorker.ready,new Promise((_,r)=>setTimeout(()=>r(Error('SW timeout')),15000))])''')
        page.wait_for_function('!!navigator.serviceWorker.controller',timeout=20000)
        check('service worker controls app',page.evaluate('!!navigator.serviceWorker.controller'))
        check('cached app shell',page.evaluate('''async()=>{const c=await caches.open('life-portfolio-v'+LP_TEST.version);return !!(await c.match('./index.html'))&&!!(await c.match('./app.js'))&&!!(await c.match('./style.css'))&&!!(await c.match('./daily-steps.js?v=1'))}'''))
        ctx.close()
        ctx,page=open_browser();page.goto(url);page.wait_for_selector('.hero')
        check('survives browser restart',page.evaluate('LP_TEST.getState().hobbies[0].name')=='公開前テスト用の趣味')
        page.wait_for_function('!!navigator.serviceWorker.controller')
        ctx.set_offline(True);page.reload();page.wait_for_selector('.hero')
        check('offline reload and data',page.evaluate('LP_TEST.getState().hobbies.length')==1)
        page.locator('[data-action="hobby-new"]:visible').first.click()
        page.locator('#modal-form [name="name"]').fill('オフライン記録')
        page.locator('#modal-form button[type=submit]').click();page.wait_for_function('LP_TEST.getState().hobbies.length===2')
        check('offline write',page.evaluate('LP_TEST.flush()'))
        page.reload();page.wait_for_selector('.hero')
        check('offline data after reload',page.evaluate('LP_TEST.getState().hobbies.length')==2)
        check('no initial page errors',not errors)
        ctx.close()
finally:
    if server:server.shutdown();server.server_close()
