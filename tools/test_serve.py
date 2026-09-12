import functools
import http.client
import http.server
import threading
import unittest
from pathlib import Path

from serve import EsploraHandler


class Upstream(http.server.BaseHTTPRequestHandler):
    calls = []

    def log_message(self, *args):
        pass

    def do_GET(self):
        self.reply()

    def do_POST(self):
        self.reply()

    def do_HEAD(self):
        self.reply()

    def reply(self):
        body = self.rfile.read(int(self.headers.get('Content-Length', 0)))
        self.calls.append((self.command, self.path, body))
        self.send_response(200)
        self.send_header('Content-Type', 'text/plain')
        self.end_headers()
        if self.command != 'HEAD':
            self.wfile.write(b'accepted')


class GatewayTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.upstream = http.server.ThreadingHTTPServer(('127.0.0.1', 0), Upstream)
        EsploraHandler.api_base = 'http://127.0.0.1:%d' % cls.upstream.server_port
        handler = functools.partial(EsploraHandler, directory=str(Path(__file__).parent.parent / 'dist'))
        cls.gateway = http.server.ThreadingHTTPServer(('127.0.0.1', 0), handler)
        for server in (cls.upstream, cls.gateway):
            threading.Thread(target=server.serve_forever, daemon=True).start()

    @classmethod
    def tearDownClass(cls):
        for server in (cls.gateway, cls.upstream):
            server.shutdown()
            server.server_close()

    def request(self, method, path, body=None, headers=None):
        connection = http.client.HTTPConnection('127.0.0.1', self.gateway.server_port, timeout=3)
        connection.request(method, path, body, headers or {})
        response = connection.getresponse()
        result = response.status, response.read()
        connection.close()
        return result

    def test_signed_transaction_forwarded_exactly(self):
        self.assertEqual(self.request('POST', '/api/tx', 'deadbeef'), (200, b'accepted'))
        self.assertEqual(Upstream.calls[-1], ('POST', '/tx', b'deadbeef'))

    def test_no_other_writes_or_get_broadcast(self):
        for method, path in [('POST', '/api/wallet'), ('POST', '/api/tx?x=1'), ('GET', '/api/broadcast?tx=deadbeef')]:
            self.assertEqual(self.request(method, path)[0], 405)

    def test_body_limits(self):
        for headers, status in [({'Content-Length': '-1'}, 400), ({'Content-Length': 'wat'}, 400), ({'Content-Length': '12000001'}, 413), ({'Transfer-Encoding': 'chunked'}, 400)]:
            self.assertEqual(self.request('POST', '/api/tx', headers=headers)[0], status)

    def test_read_and_head(self):
        self.assertEqual(self.request('GET', '/api/blocks/tip/height'), (200, b'accepted'))
        self.assertEqual(self.request('HEAD', '/api/blocks/tip/height'), (200, b''))

    def test_spa(self):
        status, body = self.request('GET', '/tx/example')
        self.assertEqual(status, 200)
        self.assertIn(b'ECX Alpha Elements Explorer', body)


if __name__ == '__main__':
    unittest.main()
