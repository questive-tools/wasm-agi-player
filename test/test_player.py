"""Plays the games in test/games in the built player, embedded from another
origin.  BROWSER is firefox, the default, or chrome."""
import functools, http.server, os, threading, time, unittest
from pathlib import Path
from webdriver import Browser

ROOT = Path(__file__).resolve().parent.parent
RED, PINK = (170, 0, 0), (255, 85, 85)  # the keeper's coat, and the sailor's hat


class Handler(http.server.SimpleHTTPRequestHandler):
    def log_message(self, *args):
        pass


def serve(directory):
    server = http.server.ThreadingHTTPServer(('127.0.0.1', 0), functools.partial(Handler, directory=str(directory)))
    threading.Thread(target=server.serve_forever, daemon=True).start()
    return server.server_port


def setUpModule():
    global browser, host, player
    host, player = serve(ROOT / 'test'), serve(ROOT / 'dist')
    browser = Browser(os.environ.get('BROWSER', 'firefox'))


def tearDownModule():
    browser.close()


def until(what, check, seconds=20):
    end = time.time() + seconds
    while time.time() < end:
        value = check()
        if value:
            return value
        time.sleep(.1)
    raise AssertionError(f'timed out waiting for {what}')


def columns(colour):
    """The columns, from 0 to 1, of a colour below the middle of the screen."""
    picture = browser.picture('#canvas')
    width, height = picture.size
    pixels = picture.load()
    return [x / width for y in range(height // 2, height, 2) for x in range(0, width, 2)
            if all(abs(a - b) < 12 for a, b in zip(pixels[x, y], colour))]


def files():
    return browser.js('''
        const found = [];
        const walk = dir => { for (const name of FS.readdir(dir)) {
            if (name === '.' || name === '..') continue;
            const path = dir + '/' + name;
            if (FS.isDir(FS.stat(path).mode)) walk(path); else found.push(path);
        } };
        walk('/home/web_user/saves');
        return found;''')


class PlayerTest(unittest.TestCase):
    def play(self, game, wait=True, **options):
        query = '&'.join(f'{k}={v}' for k, v in {'game': game, **options}.items())
        browser.open(f'http://127.0.0.1:{host}/host.html?{query}&player=http://localhost:{player}/')
        if wait:
            until('the game to start', lambda: {'agi-started', 'agi-error'} & set(self.events()))
            self.assertNotIn('agi-error', self.events(), browser.js('return errors'))
            time.sleep(1.5)
        browser.frame(0)

    def events(self):
        return browser.js('return events')

    def host_events(self):
        browser.frame(None)
        events = self.events()
        browser.frame(0)
        return events

    def test_on_screen_function_key(self):
        self.play('squall')
        browser.click('[data-key=Enter]')
        time.sleep(1)
        before = columns(PINK)
        self.assertTrue(before, 'the sailor is on the beach')
        browser.click('[data-key=F4]')
        until('the gust to blow the sailor back',
              lambda: (now := columns(PINK)) and sum(now) / len(now) < sum(before) / len(before) - .02)

    def test_on_screen_function_key_from_the_keyboard(self):
        self.play('squall')
        browser.press('Enter')
        time.sleep(1)
        before = columns(PINK)
        browser.js("document.querySelector('[data-key=F4]').focus()")
        browser.press('Enter')
        until('the gust to blow the sailor back',
              lambda: (now := columns(PINK)) and sum(now) / len(now) < sum(before) / len(before) - .02)

    def test_physical_function_key(self):
        self.play('squall')
        browser.press('Enter')
        time.sleep(1)
        before = columns(PINK)
        browser.press('F4')
        until('the gust to blow the sailor back',
              lambda: (now := columns(PINK)) and sum(now) / len(now) < sum(before) / len(before) - .02)

    def test_leaving_the_game_with_the_keyboard(self):
        self.play('squall')
        browser.press('Enter')
        browser.press('Tab')
        self.assertEqual(browser.js('return document.activeElement.id'), 'canvas', 'Tab belongs to the game')
        browser.press('Enter')
        browser.js("document.querySelector('[data-key=F4]').focus()")
        browser.press('Shift', 'Tab')
        self.assertEqual(browser.js('return document.activeElement.dataset.key'), 'F3')

    def test_typing_field(self):
        # the keeper turns into a gull when he takes the feather
        self.play('feather')
        browser.press('Enter')
        time.sleep(1)
        self.assertGreater(len(columns(RED)), 5, 'the keeper is on the shore')
        # the feather is beside the boat
        browser.press('Left')
        time.sleep(4)
        browser.write('#line', 'take feather')
        browser.click('#type button')
        time.sleep(2)
        browser.press('Enter')
        until('the keeper to become a gull', lambda: len(columns(RED)) < 5)

    def test_end_and_play_again(self):
        self.play('hello')
        browser.press('Enter')
        until('the end', lambda: browser.js("return !document.getElementById('again').hidden"))
        self.assertEqual(browser.js("return document.getElementById('text').textContent"), 'The game has ended.')
        self.assertEqual(self.host_events(), ['agi-ready', 'agi-started', 'agi-ended'])
        browser.click('#again')
        until('it to start again', lambda: self.host_events().count('agi-started') == 2)

    def test_save_and_restore(self):
        def sailor():
            now = columns(PINK)
            return sum(now) / len(now) if now else 0

        self.play('squall', id='one')
        browser.press('Enter')
        time.sleep(1)
        start = sailor()
        browser.click('[data-key=F4]')
        time.sleep(4)
        saved = sailor()
        self.assertLess(saved, start - .02)
        browser.click('[data-key=F5]')
        for key in 'Enter', 'g', 'Enter', 'Enter':  # the slot, a description, and yes
            time.sleep(1)
            browser.press(key)
        until('the save', lambda: [name.split('/')[-2] for name in files()] == ['one'])
        time.sleep(1)

        self.play('squall', id='two')
        self.assertTrue(browser.js('return Module.savePath').endswith('/two'), 'games have their own saves')

        self.play('squall', id='one')
        browser.press('Enter')
        time.sleep(1)
        self.assertAlmostEqual(sailor(), start, delta=.01)
        browser.click('[data-key=F7]')
        for key in 'Enter', 'Enter':
            time.sleep(1)
            browser.press(key)
        until('the sailor to be where he was saved', lambda: abs(sailor() - saved) < .01)

    def test_no_game(self):
        self.play('none', wait=False)
        until('an error', lambda: 'agi-error' in self.host_events())

    def test_no_webgl(self):
        global browser
        usual, browser = browser, Browser(os.environ.get('BROWSER', 'firefox'), webgl=False)
        try:
            self.play('squall', wait=False)
            until('an error', lambda: 'agi-error' in self.host_events())
            self.assertIn('WebGL', browser.js("return document.getElementById('text').textContent"))
        finally:
            browser.close()
            browser = usual

    def test_on_its_own(self):
        browser.open(f'http://localhost:{player}/')
        self.assertIn('nothing to see here', browser.js('return document.body.innerText'))
        for link in browser.js("return [...document.querySelectorAll('#about a')].map(a => a.getAttribute('href'))"):
            self.assertTrue(link.startswith('https://') or (ROOT / 'dist' / link).is_file(), link)


if __name__ == '__main__':
    unittest.main()
