"""Drive the running Shado Tech window over the DevTools port and save screenshots.

Works when there is no visible desktop (CI runner): the app's WebView2 is Chromium,
so the same page can be captured and driven over CDP. Nothing in the app is changed;
the port is opened by an environment variable at launch (run.ps1 sets it).

Usage:
  python shots.py probe            # report what the page looks like right now
  python shots.py run [steps.json] # run the step list, save PNGs, write report.txt
Stdlib only, so the app's own payload\\runtime\\python.exe can run it.
"""
import json, os, sys, time

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
from cdp import CDP

PORT = int(os.environ.get('SHADO_CDP_PORT', '9222'))
OUT = os.environ.get('SHADO_SHOTS_OUT', os.path.join(HERE, 'shots'))

def log(fh, line):
    print(line)
    fh.write(line + '\n'); fh.flush()

def wait_for(c, expr, seconds, poll=0.5):
    end = time.time() + seconds
    last = None
    while time.time() < end:
        try:
            if c.eval(expr): return True
        except Exception as e:
            last = e
        time.sleep(poll)
    if last: raise RuntimeError('wait failed: %s (%s)' % (expr, last))
    raise RuntimeError('wait timed out: %s' % expr)

def main():
    mode = sys.argv[1] if len(sys.argv) > 1 else 'probe'
    steps_path = sys.argv[2] if len(sys.argv) > 2 else os.path.join(HERE, 'steps.json')
    os.makedirs(OUT, exist_ok=True)
    report = open(os.path.join(OUT, 'report.txt'), 'w', encoding='utf-8')
    c = CDP(PORT)
    try:
        tgt = c.page()
    except Exception as e:
        log(report, 'FAIL  no DevTools target on port %d: %s' % (PORT, e))
        log(report, 'RESULT: capture impossible (no debugging port)')
        return 3
    log(report, 'target: %s' % (tgt.get('title') or tgt.get('url')))
    c.connect(tgt['webSocketDebuggerUrl'])
    c.call('Page.enable'); c.call('Runtime.enable')

    if mode == 'probe':
        info = c.eval("JSON.stringify({url:location.href,title:document.title,"
                      "unlocked:!!window.__nativeIsUnlocked,store:!!window.ShadoNativeStore,"
                      "body:(document.body.innerText||'').slice(0,300)})")
        log(report, info)
        c.close(); report.close()
        return 0

    steps = json.load(open(steps_path, encoding='utf-8'))
    ok = fail = 0
    for i, st in enumerate(steps, 1):
        kind = st.get('kind'); name = st.get('name') or st.get('file') or ('step %d' % i)
        try:
            if kind == 'js':
                c.eval(st['js'], await_promise=st.get('await', True))
            elif kind == 'wait':
                wait_for(c, st['until'], st.get('seconds', 30))
            elif kind == 'sleep':
                time.sleep(st.get('seconds', 1))
            elif kind == 'shot':
                path = os.path.join(OUT, st['file'])
                size = c.shot(path)
                if size < 20000:
                    raise RuntimeError('screenshot is only %d bytes, probably blank' % size)
                log(report, 'OK    shot %s (%d bytes)' % (st['file'], size))
                ok += 1
                continue
            else:
                raise RuntimeError('unknown step kind %r' % kind)
            log(report, 'OK    %s' % name)
            ok += 1
        except Exception as e:
            fail += 1
            log(report, 'FAIL  %s: %s' % (name, e))
            if st.get('critical'):
                log(report, 'stopped: a critical step failed')
                break
    log(report, '---')
    log(report, 'RESULT: %d OK, %d FAIL, shots in %s' % (ok, fail, OUT))
    c.close(); report.close()
    return 0 if fail == 0 else 1

if __name__ == '__main__':
    sys.exit(main())
