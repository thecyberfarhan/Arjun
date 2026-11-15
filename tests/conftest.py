import threading
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

import pytest

import arjun.core.config as mem

# arjun.core.requester reads mem.var['rate_limit'] in a decorator at IMPORT
# time (not per-call), so mem.var has to be populated before anything ever
# does `from arjun.core.requester import requester` -- including the first
# test module pytest collects. This has to run at conftest module scope,
# not inside a fixture, to land before that import.
mem.var.update({
    'rate_limit': 1000,
    'stable': False,
    'delay': 0,
    'timeout': 10,
    'kill': False,
    'include': {},
    'method': 'GET',
    'healthy_url': True,
    'disable_redirects': False,
})


class _Handler(BaseHTTPRequestHandler):
    """A tiny target: /ok serves HTML, /plain serves text/plain with no
    anomaly, everything else 404s. Just enough for requester()/stable_request()
    to have something real to hit."""
    def log_message(self, *a):
        pass

    def do_GET(self):
        if self.path.startswith('/plain'):
            self.send_response(200)
            self.send_header('Content-Type', 'text/plain')
            self.end_headers()
            self.wfile.write(b'hello')
        elif self.path.startswith('/binary'):
            self.send_response(200)
            self.send_header('Content-Type', 'image/png')
            self.end_headers()
            self.wfile.write(b'\x89PNG')
        else:
            self.send_response(200)
            self.send_header('Content-Type', 'text/html')
            self.end_headers()
            self.wfile.write(b'<html>ok</html>')

    def do_POST(self):
        self.do_GET()


@pytest.fixture(scope='session')
def server():
    httpd = ThreadingHTTPServer(('127.0.0.1', 0), _Handler)
    threading.Thread(target=httpd.serve_forever, daemon=True).start()
    yield 'http://127.0.0.1:%d' % httpd.server_address[1]
    httpd.shutdown()


@pytest.fixture(autouse=True)
def reset_mem():
    """arjun.core.config.var is a bare module-level dict every function reads
    from directly; give each test a clean, complete copy so one test's state
    can't leak into the next."""
    mem.var.clear()
    mem.var.update({
        'rate_limit': 1000,
        'stable': False,
        'delay': 0,
        'timeout': 10,
        'kill': False,
        'include': {},
        'method': 'GET',
        'healthy_url': True,
        'disable_redirects': False,
    })
    yield
    mem.var.clear()
