"""Starts the app on an emulator against mock-ha.js: measures how long a cold start takes and checks what happens when
things go wrong. Usage: run.py <apk> [--old]   
--old: with an add-on from before 1.14 (times only), --times: times only"""
import json, re, ssl, statistics, subprocess, sys, time, urllib.request

APK, OLD, ONLY_TIMES = sys.argv[1], '--old' in sys.argv, '--times' in sys.argv
PKG = 'nl.paciorek.babyfeeds'
tls = ssl._create_unverified_context()  # our own pretend server on this machine

def sh(*a, **k): return subprocess.run(a, check=k.pop('check', True), capture_output=True, text=True, **k).stdout
def adb(*a, **k): return sh('adb', *a, **k)
def ctl(**k): return json.load(urllib.request.urlopen('https://127.0.0.1:8443/ctl?' + '&'.join(f'{a}={b}' for a, b in k.items()), context=tls))

def lines():
    out = []
    for l in adb('logcat', '-d', '-v', 'epoch').splitlines():
        t = re.match(r'\s*(\d+\.\d+)', l)
        if not t: continue
        if 'ActivityTaskManager' in l and 'START u0' in l and PKG in l: out.append((float(t[1]), 'start'))
        m = re.search(r'CONSOLE.*?"BF ([^"]*)"', l)
        if m: out.append((float(t[1]), m[1]))
    return out

def wait(what, secs=40):
    end = time.time() + secs
    while time.time() < end:
        ls = lines()
        for t, m in ls:
            if m.startswith(what): return ls
        time.sleep(.5)
    pid = adb('shell', 'pidof', PKG, check=False).strip()
    print('asked:', ctl(), '\npid:', pid, '\nwindow:', *[l.strip() for l in adb('shell', 'dumpsys', 'window').splitlines() if 'mCurrentFocus' in l])
    print('\n'.join([l for l in adb('logcat', '-d').splitlines() if PKG in l or 'ANR' in l or (pid and f' {pid} ' in l)][-150:]))
    raise SystemExit(f'FAILED: no "{what}" within {secs} s, saw {[m for _, m in lines()]}')

def start(stop=True):
    if stop: adb('shell', 'am', 'force-stop', PKG); time.sleep(2)
    adb('logcat', '-c'); ctl()
    adb('shell', 'am', 'start', '-n', PKG + '/.MainActivity', '-f', '0x10000000')

def ms(ls, what):
    t0 = next(t for t, m in ls if m == 'start')
    return round(1000 * (next(t for t, m in ls if m.startswith(what)) - t0))

def check(ok, what, *more):
    print(('ok    ' if ok else 'FAILED'), what, *more, flush=True)
    if not ok: raise SystemExit(1)

def times(label, runs=7, **before):
    a, b = [], []
    for _ in range(runs):
        if before: ctl(**before)
        start(); ls = wait('fresh'); a.append(ms(ls, 'shown')); b.append(ms(ls, 'fresh'))
        asked = ctl()
        time.sleep(1)
    print(f'TIMES {label}: screen {statistics.median(a):.0f} ms, newest feeds {statistics.median(b):.0f} ms   (all: {a} / {b})')
    print('      asked:', asked, flush=True)

adb('uninstall', PKG, check=False)
adb('install', APK)
# On a slow machine Android's own home screen can stop responding, and its message would cover the app and catch the taps.
adb('shell', 'settings', 'put', 'global', 'hide_error_dialogs', '1')
adb('shell', 'am', 'broadcast', '-a', 'android.intent.action.CLOSE_SYSTEM_DIALOGS', check=False)
adb('shell', 'pm', 'clear', PKG)
adb('shell', 'pm', 'grant', PKG, 'android.permission.POST_NOTIFICATIONS', check=False)
def prefs(token='test-token'):
    xml = f"""<map><string name="mode">ha</string><string name="haUrl">https://10.0.2.2:8443</string><string name="haToken">{token}</string>
<string name="ingressPath">/api/hassio_ingress/first/</string><string name="name">Test</string><boolean name="askedNotifications" value="true"/>
<boolean name="remindersOn" value="false"/><long name="updateCheckedAt" value="{int(time.time() * 1000)}"/></map>"""
    adb('shell', f'run-as {PKG} sh -c "mkdir -p shared_prefs; cat > shared_prefs/babyfeeds.xml"', input=xml)
prefs()
ctl(old='1' if OLD else '', version=1, path='first', token='test-token', kill=1)

start(); wait('fresh', 90); time.sleep(12)  # the first start ever, while the emulator is still busy booting, then time to store the page
if OLD:
    times(('current release' if 'before/' in APK else 'this version') + ', add-on before 1.14, cold start'); sys.exit()

times('new, opened again within 10 minutes')
times('new, last session gone', kill=1)
if ONLY_TIMES: sys.exit()

start(); ls = wait('fresh'); asked = ctl()
check(not any(x.startswith('login') for x in asked), 'a recent session is used without logging in', asked)
check('304 assets.json' in asked and '200 page' not in asked and not any('img' in x for x in asked), 'page and pictures come from the phone')
check(any(re.match(r'shown [1-9]', m) or m == 'shown 0' for _, m in ls), 'last screen shown first', [m for _, m in ls])

ctl(down=1); start(); ls = wait('shown'); wait('link failed')
check(True, 'without a connection the last screen is still there')
ctl(down=''); ls = wait('fresh', 30)
check(sum(m.startswith('page') for _, m in ls) == 1, 'it connects by itself, without loading the page again')

ctl(path='second'); start(); wait('fresh', 30)
check(True, 'a changed add-on address is looked up', ctl())
ctl(version=2); start(); ls = wait('page v2', 40)
check(ls and any(m.startswith('page v1') for _, m in ls), 'a new version changes over behind the page', [m for _, m in ls])
start(); ls = wait('fresh'); check(not any(m.startswith('page v1') for _, m in ls), 'and stays')

adb('logcat', '-c'); ctl(version=3)
time.sleep(1)
size = [int(x) for x in re.search(r'(\d+)x(\d+)', adb('shell', 'wm', 'size')).groups()]
adb('shell', 'input', 'swipe', str(size[0] // 2), str(size[1] // 4), str(size[0] // 2), str(size[1] * 3 // 4), '600')
wait('page v3', 40); check(True, 'pulling down gets the newest version at once')

ctl(kill=1); adb('shell', 'input', 'keyevent', 'KEYCODE_HOME'); time.sleep(2); adb('logcat', '-c'); ctl()
start(stop=False); wait('again', 30); check(True, 'a session that ended in the background is replaced', ctl())

ctl(token='other', kill=1); start(); time.sleep(12)
left = adb('shell', f'run-as {PKG} sh -c "ls no_backup/page; cat no_backup/page/state no_backup/page/session 2>/dev/null | wc -c"', check=False).split()
check('state' not in left and 'copy' not in left and left[-1] == '0', 'a refused login deletes the saved screen and session', left)
