"""UI regression on a real HTTP origin and native IndexedDB, isolated test contexts."""
from pathlib import Path
import os
from playwright.sync_api import sync_playwright
import base64, json, sys
ROOT=Path(__file__).resolve().parents[1]
OUT=Path(os.environ.get('LP_SCREENSHOT_DIR',str(ROOT/'tests')));OUT.mkdir(parents=True,exist_ok=True)
CSS=(ROOT/'style.css').read_text().replace('assets/hero.svg','data:image/svg+xml;base64,'+base64.b64encode((ROOT/'assets/hero.svg').read_bytes()).decode())
ICON='data:image/png;base64,'+base64.b64encode((ROOT/'assets/icon-192.png').read_bytes()).decode()
JS=(ROOT/'app.js').read_text().replace('src="assets/icon-192.png"',f'src="{ICON}"')
import threading, functools
from http.server import ThreadingHTTPServer, SimpleHTTPRequestHandler
server=ThreadingHTTPServer(('127.0.0.1',0),functools.partial(SimpleHTTPRequestHandler,directory=str(ROOT)))
threading.Thread(target=server.serve_forever,daemon=True).start()
TEST_URL=os.environ.get('LP_TEST_URL') or f'http://127.0.0.1:{server.server_port}/'
results=[]
def check(name,condition):
    assert condition,name
    results.append(name);print('PASS',name,flush=True)
with sync_playwright() as p:
    b=p.chromium.launch(**({'executable_path':os.environ['LP_CHROMIUM']} if os.environ.get('LP_CHROMIUM') else {}),args=['--no-sandbox'])
    errors=[]
    def load(snapshot=None, width=390,height=844):
        pg=b.new_page(viewport={'width':width,'height':height},device_scale_factor=1,accept_downloads=True)
        pg.set_default_timeout(4500)
        pg.on('pageerror',lambda e:errors.append(str(e)))
        pg.goto(TEST_URL);pg.wait_for_selector('.hero')
        if snapshot:
            pg.evaluate("""s=>new Promise((resolve,reject)=>{const r=indexedDB.open('life-portfolio-local',1);r.onsuccess=()=>{const db=r.result;const tx=db.transaction('app','readwrite');tx.objectStore('app').put(JSON.parse(s),'state');tx.oncomplete=()=>{db.close();resolve()};tx.onerror=()=>reject(tx.error)}})""",snapshot)
            pg.reload();pg.wait_for_selector('.hero')
        return pg
    page=load()
    def act(a,more='',last=False):
        loc=page.locator(f'[data-action="{a}"]{more}:visible')
        (loc.last if last else loc.first).click()
    def submit():
        page.locator('#modal-form button[type=submit]').click();page.wait_for_function("!document.querySelector('#modal-form button[type=submit]')?.disabled")
    def f(name,value,form='#modal-form'):
        loc=page.locator(f'{form} [name="{name}"]');loc.fill(value)
    def sel(name,value,form='#modal-form'):
        page.locator(f'{form} [name="{name}"]').select_option(value)
    def st():return page.evaluate('LP_TEST.getState()')
    def tab(key,value):act('sub',f'[data-key="{key}"][data-val="{value}"]')
    def nav(to):act('nav',f'[data-to="{to}"]',True)
    check('empty start without fabricated progress',page.evaluate('LP_TEST.aggregate().p') is None)
    check('59 curated suggestions',page.evaluate('LP_DATA.suggestions.length')==59)
    act('hobby-new');page.locator('#modal-form [name=name]:focus').wait_for();f('name','料理');f('category','料理・食');sel('type','目標達成型');sel('status','挑戦中');page.locator('#modal-form summary').click();f('goal','おいしく料理する');f('baseline','レシピを見て作る');submit()
    print('Hobby form result',page.locator('#toast').inner_text(),page.locator('#modal-root').inner_text(),errors,flush=True)
    page.wait_for_function("LP_TEST.getState().hobbies.length===1 && LP_TEST.getState().hobbies[0].name==='料理'")
    check('create hobby',len(st()['hobbies'])==1 and st()['hobbies'][0]['name']=='料理')
    act('goal-new');f('title','鶏胸肉を焼ける');f('criterion','しっかり加熱しつつ柔らかい');submit()
    tab('detail','goals');act('goal-new');f('title','味付けを調整できる');submit();page.locator('input[data-action="goal-toggle"]').first.check()
    check('goal ratio 1/2 = 50%',page.evaluate('LP_TEST.aggregate().p')==50)
    check('progress reason history',st()['progressHistory'][-1]['kind']=='達成')
    tab('detail','overview');act('level-edit');sel('level','3');f('note','自力で調理した');submit();check('level independently updated',st()['hobbies'][0]['level']==3 and page.evaluate('LP_TEST.aggregate().p')==50)
    tab('detail','tips');act('tip-new');f('title','下処理');f('content','表面の水分を拭く');submit();act('tip-favorite');act('tip-state');sel('status','効果あり');submit();check('tip favorite and state',st()['hobbies'][0]['tips'][0]['favorite'] and st()['hobbies'][0]['tips'][0]['status']=='効果あり')
    tab('detail','logs');act('log-new');f('content','調理を試した');f('achievement','味付けを調整できる');f('improve','火加減を改善');f('next','違うスパイスで試す');page.locator('[name="createGoal"]').check();page.locator('#modal-form summary').click();sel('fun','5');f('cost','500');f('minutes','20');page.locator('[name="photo"]').set_input_files(str(ROOT/'assets/icon-192.png'));submit();check('practice log and compressed photo',len(st()['hobbies'][0]['logs'])==1 and st()['hobbies'][0]['logs'][0]['photo'].startswith('data:image/jpeg'))
    check('existing achievement completed without duplicates',len(st()['hobbies'][0]['goals'])==2 and page.evaluate('LP_TEST.aggregate().p')==100)
    tab('detail','metrics');act('metric-new');f('name','作れる料理');f('unit','品');f('value','1');submit();act('metric-value');f('value','4');submit();check('metric values and chart',len(st()['hobbies'][0]['metrics'][0]['values'])==2 and page.locator('.chart').count()>0)
    tab('detail','overview');act('research-coach');check('coach opens with hobby',page.locator('#research-form [name="hobbyId"]').input_value()==st()['hobbies'][0]['id']);f('question','どうすれば味付けを安定できる？','#research-form');f('theme','味付け','#research-form');page.locator('[name="selectedLogs"]').first.check();check('precise question includes selected context', '調理を試した' in page.locator('#prompt-preview').input_value() and '下処理' not in page.locator('#prompt-preview').input_value())
    f('budget','500円','#research-form');check('specific condition included','500円' in page.locator('#prompt-preview').input_value());page.locator('#prompt-preview').fill('手動編集した質問');nav('home');nav('research');check('manual prompt and tab retention',page.locator('#prompt-preview').input_value()=='手動編集した質問');act('research-save');submit();check('question history',st()['questions'][0]['prompt']=='手動編集した質問')
    act('template-save');f('name','練習相談');submit();check('template saved',len(st()['templates'])==1)
    tab('research','import');act('ai-import');sel('hobbyId',st()['hobbies'][0]['id']);f('json',json.dumps({'schema':'life-portfolio-ai-v1','tips':[{'title':'下処理','content':'duplicate'},{'title':'温度管理','content':'温度を確認する'}],'goals':[{'title':'温度を測れる','criterion':'温度計を使う'}],'themes':['温度計']},ensure_ascii=False));submit();check('AI preview rejects duplicate',page.locator('#modal-form input[name="selected"][disabled]').count()==1);submit();check('AI import never marks learned',len(st()['hobbies'][0]['tips'])==2 and st()['hobbies'][0]['tips'][-1]['status']=='未実践' and not st()['hobbies'][0]['goals'][-1]['done']);act('undo-import');check('AI import undo',len(st()['hobbies'][0]['tips'])==1 and len(st()['hobbies'][0]['goals'])==2)
    check('invalid backup shape rejected',page.evaluate("()=>{const x=LP_TEST.getState();x.visions=[{id:'broken',name:'broken',hobbyIds:'bad'}];try{LP_TEST.normalize(x);return false}catch{return true}}"))
    check('invalid JSON rejected',page.evaluate("()=>{try{LP_TEST.parseAI('{bad');return false}catch{return true}}"))
    nav('portfolio');tab('portfolio','visions');act('vision-new');f('name','料理が得意な人');page.locator('[name="hobbyIds"]').check();submit();check('vision linked to hobby',len(st()['visions'][0]['hobbyIds'])==1)
    tab('portfolio','inbox');act('inbox-new');f('title','陶芸が気になる');f('url','https://example.com/');submit();check('inbox recorded',len(st()['inbox'])==1)
    nav('home');act('nav','[data-to="discover"]');act('suggest-feedback','[data-val="興味なし"]');check('suggestion feedback',len(st()['feedback'])>=1);act('suggest-try');submit();check('trial created',st()['hobbies'][-1]['trial']);act('trial-review');f('content','体験した');submit();check('trial review',not st()['hobbies'][-1]['trial'] and st()['hobbies'][-1]['status']=='継続中')
    act('review-list');act('review-start','[data-val="weekly"]');f('learned','料理が上達した');submit();check('weekly review',len(st()['reviews'])==1)
    nav('settings');act('theme-toggle');check('dark theme',page.locator('html').get_attribute('data-theme')=='dark');act('theme-toggle');
    act('nav','[data-to="guide"]');check('guide generated from features',page.locator('.guide-step').count()==7)
    nav('growth');tab('growth','achievements');act('achievement-new');f('title','一人で花束を作る');f('newHobby','花束');submit();check('direct achievement with new hobby',len(st()['hobbies'])==3)
    check('free enjoyment hobby progress hidden',page.evaluate('LP_TEST.rate(LP_TEST.getState().hobbies.at(-1))') is None)
    nav('settings');page.evaluate('LP_TEST.flush()');snap=page.evaluate("JSON.stringify(LP_TEST.getState())");check('native saved state serializes for backup',bool(snap) and len(json.loads(snap)['hobbies'])==3)
    check('backup reminder due before first export',page.evaluate('LP_TEST.backupDue()'))
    check('calendar export recurrence and local time',page.evaluate("LP_TEST.calendarContent(7,'2026-12-12','20:00').includes('RRULE:FREQ=DAILY;INTERVAL=7') && LP_TEST.calendarContent(7,'2026-12-12','20:00').includes('DTSTART:20261212T200000')"))
    act('calendar-export');f('date','2026-12-12');f('time','20:00');f('days','7')
    with page.expect_download() as cal:submit()
    calendar=Path(cal.value.path()).read_text();check('calendar actual ICS download', 'BEGIN:VALARM' in calendar and 'INTERVAL=7' in calendar)
    with page.expect_download() as download:act('backup-export')
    path=download.value.path();check('backup downloadable JSON',json.loads(Path(path).read_text())['schema']=='life-portfolio-backup-v1')
    check('backup export timestamp and reminder reset',bool(st()['lastBackupExport']) and not page.evaluate('LP_TEST.backupDue()'))
    # Backup restore using actual downloaded file
    act('backup-import');page.locator('[name="file"]').set_input_files(str(path));submit();page.locator('[name="confirm"]').check();submit();check('backup restore through preview',len(st()['hobbies'])==3)
    page2=load(snap,820,1180);check('restore serialized state into native IndexedDB',len(page2.evaluate('LP_TEST.getState().hobbies'))==3)
    check('tablet width no overflow',page2.evaluate('document.documentElement.scrollWidth<=innerWidth'))
    page2.locator('#toast').evaluate("e=>{e.classList.remove('show');e.style.display='none'}");page2.screenshot(path=str(OUT/'life-portfolio-ipad.png'))
    nav('home');page.evaluate("window.scrollTo(0,0);document.querySelector('#toast').style.display='none'");page.screenshot(path=str(OUT/'life-portfolio-home.png'))
    nav('growth');tab('growth','summary');page.evaluate('window.scrollTo(0,0)');page.screenshot(path=str(OUT/'life-portfolio-growth.png'))
    check('mobile width no overflow',page.evaluate('document.documentElement.scrollWidth<=innerWidth'))
    check('no uncaught JavaScript errors',not errors)
    tab('growth','compare');check('BEFORE AFTER baseline and measurements','レシピを見て作る' in page.locator('#app').inner_text() and '1 → 4' in page.locator('#app').inner_text())
    tab('growth','map');act('relations-edit');page.locator('[name="relations"]').first.check();submit();check('SKILL MAP relationship saved',len(st()['hobbies'][0]['relations'])==1)
    tab('growth','timeline');check('LIFE ARCHIVE contains practice and achievement','調理を試した' in page.locator('#app').inner_text() and '鶏胸肉を焼ける' in page.locator('#app').inner_text())
    nav('research');tab('research','builder');act('research-mode','[data-val="QUICK"]');check('QUICK mode',st()['draft']['mode']=='QUICK')
    act('research-mode','[data-val="DEEP"]');check('DEEP mode exposes conditions',page.locator('#research-form [name="budget"]').is_visible())
    tab('research','history');act('question-follow');check('follow-up uses saved question',len(st()['draft']['selectedQuestions'])==1)
    nav('settings');act('review-settings');f('weekly','0');submit();check('review reminder can be disabled',st()['settings']['weekly']==0)
    check('review due boundaries',page.evaluate("()=>{const old=state;try{state={...state,created:'2020-01-01',reviews:[],settings:{...state.settings,weekly:7}};return reviewDue().some(x=>x[0]==='weekly')}finally{state=old}}"))
    check('disabled review does not become due',page.evaluate("()=>{const old=state;try{state={...state,created:'2020-01-01',reviews:[],settings:{...state.settings,weekly:0}};return !reviewDue().some(x=>x[0]==='weekly')}finally{state=old}}"))
    page.evaluate("()=>{skillCheck(state.hobbies[0])}")
    f('note','再確認テスト');submit();check('SKILL CHECK preserves level',st()['hobbies'][0]['level']==3 and bool(st()['hobbies'][0]['lastCheck']) and st()['hobbies'][0]['logs'][-1]['content']=='能力の再確認：現在もできる')
    check('all photos remain in actual backup',json.loads(Path(path).read_text())['hobbies'][0]['logs'][0]['photo'].startswith('data:image/jpeg'))
    page.evaluate('LP_TEST.flush()');page.reload();page.wait_for_selector('.hero');check('photo and relationships survive reload',st()['hobbies'][0]['logs'][0]['photo'].startswith('data:image/jpeg') and len(st()['hobbies'][0]['relations'])==1)
    page.evaluate("()=>{window.originalDbPut=dbPut;dbPut=()=>Promise.reject(new DOMException('Test quota failure','QuotaExceededError'))}")
    nav('settings');act('theme-toggle');page.evaluate('LP_TEST.flush()');check('failed write shows persistent warning',page.locator('#storage-warning').is_visible())
    before=st();act('backup-import');page.locator('[name="file"]').set_input_files(str(path));submit();page.locator('[name="confirm"]').check();submit();check('failed restore rolls back current state',st()['hobbies']==before['hobbies'] and st()['settings']==before['settings'])
    page.keyboard.press('Escape');page.evaluate('dbPut=window.originalDbPut;save()');check('storage recovers after failed write',page.evaluate('LP_TEST.flush()'))
    nav('home');page.evaluate("document.querySelector('#toast').style.display='none';window.scrollTo(0,0)");page.screenshot(path=str(OUT/'life-portfolio-dark.png'))
    for width in [320,375,390,430,768,820,1024]:
        page.set_viewport_size({'width':width,'height':900});check(f'layout width {width}',page.evaluate('document.documentElement.scrollWidth<=innerWidth'))
    nav('research');tab('research','builder')
    page.context.grant_permissions(['clipboard-read','clipboard-write'],origin=page.evaluate('location.origin'))
    page.locator('#prompt-preview').fill('コピー動作の確認')
    page.context.route('https://chatgpt.com/**',lambda route:route.fulfill(status=200,content_type='text/html',body='test'))
    with page.context.expect_page() as opened:act('research-open')
    target=opened.value
    target.wait_for_load_state()
    check('ChatGPT destination without query using intercepted request',target.url=='https://chatgpt.com/')
    target.close();page.bring_to_front()
    check('clipboard contains edited prompt',page.evaluate('navigator.clipboard.readText()')=='コピー動作の確認')
    b.close()
print(f'{len(results)} checks passed')
(ROOT/'tests'/'real-results.txt').write_text('\n'.join('PASS '+x for x in results)+f'\n{len(results)} checks passed\n',encoding='utf-8')
