"""End-to-end scenarios: Arjun run as a user runs it, against pages that behave like real ones.

Each scenario starts a local server and runs `python -m arjun` on it with a small wordlist,
then checks exactly which parameters were reported.
"""
import json
import os
import subprocess
import sys
import threading
from http.server import ThreadingHTTPServer

import pytest

import random, time
from http.server import BaseHTTPRequestHandler
from urllib.parse import urlsplit, parse_qs
HITS = {'rl': 0}
class H(BaseHTTPRequestHandler):
    def log_message(self, *a): pass
    def out(self, code, body, ctype='text/html', extra=()):
        b = body.encode(); self.send_response(code); self.send_header('Content-Type', ctype)
        for k, v in extra: self.send_header(k, v)
        self.send_header('Content-Length', str(len(b))); self.end_headers(); self.wfile.write(b)
    def page(self, extra=''):
        return f'<html><body><h1>Shop</h1><p>nonce {random.getrandbits(64):x} at {time.time()}</p>{extra}<p>' + 'lorem ipsum ' * 50 + '</p></body></html>'
    def do_GET(self):
        u = urlsplit(self.path); q = parse_qs(u.query, keep_blank_values=True)
        if u.path == '/static':
            return self.out(200, '<html><body>static page' + (f' debug={q["debug"][0]}' if 'debug' in q else '') + '</body></html>')
        if u.path == '/dynamic':
            return self.out(200, self.page('<div>ADMIN PANEL</div>' if 'admin' in q else ''))
        if u.path == '/dynamic-none':
            return self.out(200, self.page())
        if u.path == '/status':
            if 'preview' in q: return self.out(302, '', extra=[('Location', '/login')])
            return self.out(200, '<html><body>article</body></html>')
        if u.path == '/ratelimited':
            HITS['rl'] += 1
            if HITS['rl'] > 15: return self.out(429, 'slow down', extra=[('Retry-After', '1')])
            return self.out(200, '<html>rl page' + (' SECRET' if 'token' in q else '') + '</html>')
        return self.out(404, 'no')
    def do_POST(self):
        n = int(self.headers.get('Content-Length') or 0); raw = self.rfile.read(n)
        if self.path == '/api':
            try: data = json.loads(raw or b'{}')
            except ValueError: data = {}
            body = {'ok': True, 'request_id': random.getrandbits(32)}
            if 'role' in data: body['role'] = str(data['role'])
            return self.out(200, json.dumps(body), 'application/json')
        return self.out(404, 'no')

class Quotes(H):
    """A page whose visible words change on every request, like a rotating quote or news ticker."""
    def do_GET(self):
        if self.path.startswith('/quotes'):
            words = random.sample(['alpha', 'bravo', 'charlie', 'delta', 'echo', 'foxtrot', 'golf', 'hotel', 'india', 'juliet'], 4)
            return self.out(200, '<html><body>quote of the moment: ' + ' '.join(words) + '</body></html>')
        return super().do_GET()


WORDS = ['id', 'q', 'page', 'debug', 'admin', 'role', 'preview', 'token', 'sort', 'limit', 'user', 'lang',
         'search', 'filter', 'callback', 'format', 'redirect', 'next', 'email', 'type']
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


@pytest.fixture(scope='module')
def site():
    s = ThreadingHTTPServer(('127.0.0.1', 0), Quotes)
    threading.Thread(target=s.serve_forever, daemon=True).start()
    yield 'http://127.0.0.1:%d' % s.server_address[1]
    s.shutdown()


@pytest.fixture(scope='module')
def wordlist(tmp_path_factory):
    p = tmp_path_factory.mktemp('wl') / 'params.txt'
    p.write_text('\n'.join(WORDS) + '\n')
    return str(p)


def arjun(url, wordlist, tmp_path, *extra):
    out = tmp_path / 'out.json'
    subprocess.run([sys.executable, '-m', 'arjun', '-u', url, '-w', wordlist, '-oJ', str(out), '-q', *extra],
                   cwd=ROOT, capture_output=True, text=True, timeout=120)
    data = json.loads(out.read_text()) if out.exists() else {}
    return sorted(p for v in data.values() for p in v.get('params', []))


def test_reflected_parameter_on_a_static_page(site, wordlist, tmp_path):
    assert arjun(site + '/static', wordlist, tmp_path) == ['debug']


def test_hidden_parameter_on_a_page_with_a_nonce_and_timestamp(site, wordlist, tmp_path):
    # upstream compared only line counts on dynamic pages and missed this completely
    assert arjun(site + '/dynamic', wordlist, tmp_path) == ['admin']


def test_dynamic_page_without_hidden_parameters_reports_nothing(site, wordlist, tmp_path):
    assert arjun(site + '/dynamic-none', wordlist, tmp_path) == []


def test_page_whose_words_change_every_request_reports_nothing(site, wordlist, tmp_path):
    assert arjun(site + '/quotes', wordlist, tmp_path) == []


def test_json_body_parameter(site, wordlist, tmp_path):
    assert arjun(site + '/api', wordlist, tmp_path, '-m', 'JSON') == ['role']


def test_parameter_that_only_changes_the_status_code(site, wordlist, tmp_path):
    assert arjun(site + '/status', wordlist, tmp_path) == ['preview']
