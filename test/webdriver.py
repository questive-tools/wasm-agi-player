"""A minimal WebDriver client for Firefox and Chrome."""
import base64, io, json, os, socket, subprocess, time, urllib.error, urllib.request
from PIL import Image

SPECIAL = {'Enter': '\ue007', 'Tab': '\ue004', 'Shift': '\ue008', 'Left': '\ue012', 'F4': '\ue034'}


def free_port():
    with socket.socket() as s:
        s.bind(('127.0.0.1', 0))
        return s.getsockname()[1]


class Browser:
    def __init__(self, name, width=900, height=800, webgl=True):
        port = free_port()
        size = [f'--width={width}', f'--height={height}']
        if name == 'firefox':
            command = ['geckodriver', '--port', str(port), '--marionette-port', str(free_port())]
            # Without a graphics card, Firefox only has WebGL on a display, such as Xvfb
            headless = [] if os.environ.get('HEADLESS') == 'no' else ['-headless']
            options = {'moz:firefoxOptions': {'args': [*headless, *size], 'prefs': {
                'webgl.force-enabled': webgl, 'webgl.disabled': not webgl}}}
        else:
            command = ['chromedriver', f'--port={port}']
            options = {'goog:chromeOptions': {'args': [
                '--headless=new', '--no-sandbox', f'--window-size={width},{height}', '--enable-unsafe-swiftshader' if webgl else '--disable-3d-apis']}}
        self.driver = subprocess.Popen(command, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        self.url, self.session = f'http://127.0.0.1:{port}', ''
        try:
            for _ in range(100):
                try:
                    self.call('GET', '/status')
                    break
                except OSError:
                    time.sleep(.1)
            new = self.call('POST', '/session', {'capabilities': {'alwaysMatch': options}})
            self.session = f"/session/{new['sessionId']}"
        except BaseException:
            self.driver.kill()
            raise

    def call(self, method, path, data=None):
        request = urllib.request.Request(
            self.url + self.session + path, method=method, headers={'Content-Type': 'application/json'},
            data=None if data is None else json.dumps(data).encode())
        try:
            with urllib.request.urlopen(request, timeout=60) as response:
                return json.load(response)['value']
        except urllib.error.HTTPError as error:
            raise RuntimeError(json.load(error)['value']['message']) from None

    def open(self, url):
        self.call('POST', '/url', {'url': url})

    def js(self, code, *args):
        return self.call('POST', '/execute/sync', {'script': code, 'args': args})

    def frame(self, index):
        self.call('POST', '/frame', {'id': index})

    def find(self, css):
        return next(iter(self.call('POST', '/element', {'using': 'css selector', 'value': css}).values()))

    def click(self, css):
        self.call('POST', f'/element/{self.find(css)}/click', {})

    def write(self, css, text):
        self.call('POST', f'/element/{self.find(css)}/value', {'text': text})

    def press(self, *keys):
        """Press keys together, and release them."""
        keys = [SPECIAL.get(key, key) for key in keys]
        actions = [{'type': 'keyDown', 'value': key} for key in keys] + [{'type': 'pause', 'duration': 80}]
        actions += [{'type': 'keyUp', 'value': key} for key in reversed(keys)]
        self.call('POST', '/actions', {'actions': [{'type': 'key', 'id': 'keyboard', 'actions': actions}]})

    def picture(self, css):
        shot = self.call('GET', f'/element/{self.find(css)}/screenshot')
        return Image.open(io.BytesIO(base64.b64decode(shot))).convert('RGB')

    def close(self):
        try:
            self.call('DELETE', '')
        finally:
            self.driver.terminate()
            self.driver.wait()
