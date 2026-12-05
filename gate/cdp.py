"""Minimal CDP client over a raw WebSocket, stdlib only."""
import base64, json, os, socket, struct, time, urllib.request

class CDP:
    def __init__(self, port=9222, host='127.0.0.1', timeout=20):
        self.host, self.port, self.timeout = host, port, timeout
        self.sock = None; self.next_id = 0

    def targets(self):
        url = 'http://%s:%d/json' % (self.host, self.port)
        with urllib.request.urlopen(url, timeout=self.timeout) as r:
            return json.loads(r.read().decode('utf-8'))

    def page(self):
        pages = [t for t in self.targets() if t.get('type') == 'page']
        if not pages: raise RuntimeError('no page target')
        return pages[0]

    def connect(self, ws_url):
        path = ws_url.split('://', 1)[1]
        hostport, _, rest = path.partition('/')
        host, _, port = hostport.partition(':')
        port = int(port or 80)
        key = base64.b64encode(os.urandom(16)).decode()
        s = socket.create_connection((host, port), timeout=self.timeout)
        req = ('GET /%s HTTP/1.1\r\nHost: %s:%d\r\nUpgrade: websocket\r\nConnection: Upgrade\r\n'
               'Sec-WebSocket-Key: %s\r\nSec-WebSocket-Version: 13\r\n\r\n') % (rest, host, port, key)
        s.sendall(req.encode())
        head = b''
        while b'\r\n\r\n' not in head:
            chunk = s.recv(4096)
            if not chunk: raise RuntimeError('handshake closed')
            head += chunk
        if '101' not in head.split(b'\r\n', 1)[0].decode(): raise RuntimeError('handshake failed')
        self.sock = s

    def _send(self, text):
        data = text.encode('utf-8'); mask = os.urandom(4); n = len(data)
        hdr = b'\x81'
        if n < 126: hdr += bytes([0x80 | n])
        elif n < 65536: hdr += bytes([0x80 | 126]) + struct.pack('>H', n)
        else: hdr += bytes([0x80 | 127]) + struct.pack('>Q', n)
        self.sock.sendall(hdr + mask + bytes(b ^ mask[i % 4] for i, b in enumerate(data)))

    def _recv_exact(self, n):
        out = b''
        while len(out) < n:
            chunk = self.sock.recv(n - len(out))
            if not chunk: raise RuntimeError('socket closed')
            out += chunk
        return out

    def _recv(self):
        while True:
            b1, b2 = self._recv_exact(2)
            opcode = b1 & 0x0F; masked = b2 & 0x80; ln = b2 & 0x7F
            if ln == 126: ln = struct.unpack('>H', self._recv_exact(2))[0]
            elif ln == 127: ln = struct.unpack('>Q', self._recv_exact(8))[0]
            mask = self._recv_exact(4) if masked else None
            payload = self._recv_exact(ln) if ln else b''
            if mask: payload = bytes(b ^ mask[i % 4] for i, b in enumerate(payload))
            if opcode == 0x9:
                self.sock.sendall(b'\x8a' + bytes([len(payload)]) + payload); continue
            if opcode == 0x8: raise RuntimeError('closed by peer')
            if opcode in (0x1, 0x2, 0x0): return payload.decode('utf-8', 'replace')

    def call(self, method, params=None, timeout=None):
        self.next_id += 1; mid = self.next_id
        self._send(json.dumps({'id': mid, 'method': method, 'params': params or {}}))
        deadline = time.time() + (timeout or self.timeout)
        while time.time() < deadline:
            msg = json.loads(self._recv())
            if msg.get('id') == mid:
                if 'error' in msg: raise RuntimeError('%s: %s' % (method, msg['error']))
                return msg.get('result', {})
        raise RuntimeError('timeout waiting for %s' % method)

    def eval(self, expression, await_promise=True):
        r = self.call('Runtime.evaluate', {'expression': expression, 'awaitPromise': await_promise,
                                          'returnByValue': True, 'userGesture': True})
        if r.get('exceptionDetails'): raise RuntimeError('eval failed: ' + json.dumps(r['exceptionDetails'])[:300])
        return r.get('result', {}).get('value')

    def shot(self, path):
        r = self.call('Page.captureScreenshot', {'format': 'png', 'captureBeyondViewport': False}, timeout=40)
        data = base64.b64decode(r['data'])
        open(path, 'wb').write(data); return len(data)

    def close(self):
        try: self.sock.close()
        except Exception: pass
