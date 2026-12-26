"""1.88 (owner Dec 26: the guest picture was a strip of the chat): runs the REAL picture code of content.js on
tests/mock_shot_place.html in a throwaway Chromium. A right picture is saved; one taken while the page scrolls, of another
place, or with something over the box is refused. Run: python tests/shot_place_check.py"""
import asyncio, base64, functools, http.server, pathlib, sys, threading
from playwright.async_api import async_playwright
ROOT = pathlib.Path(__file__).resolve().parents[1]
OUT = pathlib.Path(sys.argv[1]) if len(sys.argv) > 1 else None


class H(http.server.SimpleHTTPRequestHandler):
    def log_message(self, *a): pass


async def main():
    srv = http.server.ThreadingHTTPServer(('127.0.0.1', 0), functools.partial(H, directory=str(ROOT)))
    threading.Thread(target=srv.serve_forever, daemon=True).start()
    url = f'http://127.0.0.1:{srv.server_port}/tests/mock_shot_place.html'
    bad = 0
    async with async_playwright() as pw:
        br = await pw.chromium.launch()

        async def run(name, want, between='', after='', before='', wrong=False, dom=False):
            nonlocal bad
            pg = await br.new_page(viewport={'width': 1100, 'height': 800})
            await pg.goto(url); await pg.wait_for_function('window.HP && window.HP.ready')
            snap = lambda: pg.screenshot(type='png')
            uri = lambda b: 'data:image/png;base64,' + base64.b64encode(b).decode()
            if before: await pg.evaluate(before)
            stale = uri(await snap())
            prep = await pg.evaluate('HP.prepareShot(true)')
            res = {'ok': False}
            if dom:
                res = await pg.evaluate('(async()=>({ok: await HP.finishShot(null), err: HP.err}))()')
            elif prep['ok']:
                full = stale if wrong else uri(await snap())
                if between: await pg.evaluate(between)
                h = await pg.evaluate('HP.shotHide()')
                if h['ok']:
                    guest = uri(await snap())
                    if after: await pg.evaluate(after)
                    res = await pg.evaluate('([f,g])=>(async()=>({ok: await HP.finishShot(f,"cdp",g), err: HP.err}))()', [full, guest])
                else:
                    res = {'ok': False, 'err': h['error']}
            saved = await pg.evaluate('saved')
            good = bool(res['ok']) == want and bool(saved) == want
            bad += not good
            print('OK ' if good else 'BAD', name, '→', 'saved' if res['ok'] else 'refused: ' + str(res.get('err') or prep.get('error')), await pg.evaluate('HP.last'))
            if OUT and saved:
                for k in ('full', 'guest'):
                    (OUT / f'{name}_{k}.jpg').write_bytes(base64.b64decode(saved[k].split(',')[1]))
            await pg.close()

        await run('normal', True)
        await run('scrolled_to_chat_between', False, between='scrollTo(0, 900)')
        await run('scrolled_a_little_between', False, between='scrollBy(0, 40)')
        await run('scrolled_after', False, after='scrollBy(0, 300)')
        await run('old_screen', False, before='scrollTo(0, 900)', wrong=True)
        await run('box_grew_between', False, between="document.getElementById('grow').style.height='60px'")
        await run('bubble_before', True, before="document.getElementById('tip').style.display='block'")
        await run('bubble_during', False, between="document.getElementById('tip').style.display='block'")
        await run('chat_scrolled', True, before="document.getElementById('chat').scrollTop=9999")
        await run('drawn', True, before="document.getElementById('chat').scrollTop=9999", dom=True)
        await run('started_low', True, before='scrollTo(0, 900)')
        await br.close()
    srv.shutdown()
    print('ALL OK' if not bad else f'{bad} WRONG')
    return bad

if __name__ == '__main__':
    sys.exit(1 if asyncio.run(main()) else 0)
