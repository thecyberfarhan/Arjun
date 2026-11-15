import os

import pytest
import requests

from arjun.core.importer import importer
from arjun.core.parsing import parse_params
from arjun.core.requester import requester
from arjun.core.utils import stable_request


def write(tmp_path, name, content):
    path = tmp_path / name
    path.write_text(content, encoding='utf-8')
    return str(path)


# -- importer(): used to give up after the very first line it read, so a
# leading blank line (or a comment) made the whole import silently return
# nothing. --------------------------------------------------------------

def test_importer_skips_leading_blank_lines(tmp_path):
    path = write(tmp_path, 'urls.txt', '\n\nhttp://example.com/one\nhttp://example.com/two\n')
    result = importer(path, 'GET', {}, '')
    assert [r['url'] for r in result] == ['http://example.com/one', 'http://example.com/two']


def test_importer_returns_empty_for_genuinely_unrecognised_file(tmp_path):
    path = write(tmp_path, 'notes.txt', 'these are just some notes\nnot URLs or requests\n')
    assert importer(path, 'GET', {}, '') == []


def test_importer_dispatches_burp_xml(tmp_path):
    # burp_regex matches real Burp Suite XML export indentation exactly
    # (4 spaces before each tag inside <item>) -- this mirrors that format
    xml = (
        '<?xml version="1.0"?>\n<items>\n<item>\n'
        '    <url><![CDATA[http://example.com/login]]></url>\n'
        '    <host ip="1.2.3.4">example.com</host>\n'
        '    <port>80</port>\n'
        '    <protocol>http</protocol>\n'
        '    <method><![CDATA[POST]]></method>\n'
        '    <path>/login</path>\n'
        '    <extension></extension>\n'
        '    <request base64="false"><![CDATA[POST /login HTTP/1.1\n'
        'Host: example.com\n\nusername=admin&password=secret]]></request>\n'
        '    <status>200</status>\n'
        '    <responselength>100</responselength>\n'
        '    <mimetype>HTML</mimetype>\n'
        '</item>\n</items>\n'
    )
    path = write(tmp_path, 'burp.xml', xml)
    result = importer(path, 'GET', {}, '')
    assert len(result) == 1
    # used to be the raw request-body string; requester() needs a dict
    assert result[0]['include'] == {'username': 'admin', 'password': 'secret'}


# -- urls_import() (via importer()): --include used the wrong dict key
# ('data' instead of 'include'), so requester() never saw it. -----------

def test_urls_import_wires_include_through(tmp_path):
    path = write(tmp_path, 'urls.txt', 'http://example.com/one\n')
    result = importer(path, 'GET', {}, 'a=1&b=2')
    assert 'include' in result[0]
    assert 'data' not in result[0]
    assert result[0]['include'] == {'a': '1', 'b': '2'}


# -- parse_params(): a single malformed token ('&' with nothing around it,
# or a bare flag) used to wipe every parameter already parsed. ----------

def test_parse_params_json():
    assert parse_params('{"a": "1", "b": "2"}') == {'a': '1', 'b': '2'}


def test_parse_params_query_string():
    assert parse_params('a=1&b=2') == {'a': '1', 'b': '2'}


def test_parse_params_bad_token_does_not_wipe_prior_params():
    assert parse_params('a=1&b=2&flag&c=3') == {'a': '1', 'b': '2', 'c': '3'}


def test_parse_params_empty_and_none():
    assert parse_params('') == {}
    assert parse_params(None) == {}


def test_parse_params_passes_through_a_dict():
    # importer() now calls this with values that are already dicts in some
    # paths (e.g. a pre-parsed --include); it must be idempotent
    assert parse_params({'x': '1'}) == {'x': '1'}


# -- requester(): `payload={}` as a default argument is evaluated once, at
# import time, and was mutated in place -- so two calls that both rely on
# the default shared and leaked state between unrelated requests. -------

def test_requester_default_payload_does_not_leak_between_calls(server):
    headers = {'User-Agent': 'arjun-tests'}
    r1 = {'url': server + '/', 'method': 'GET', 'headers': dict(headers), 'include': {'leaked': 'yes'}}
    r2 = {'url': server + '/', 'method': 'GET', 'headers': dict(headers), 'include': {}}

    requester(r1)  # uses the default payload={} the first time

    sent = {}
    orig_get = requests.get

    def spy(url, params=None, **kw):
        sent['params'] = dict(params or {})
        return orig_get(url, params=params, **kw)

    requests.get = spy
    try:
        requester(r2)  # should NOT see 'leaked' from the previous call
    finally:
        requests.get = orig_get
    assert 'leaked' not in sent['params']


def test_requester_ignores_non_dict_include_instead_of_crashing(server):
    # importer()/parse_params() always hand requester() a dict now, but the
    # function is part of the public API -- a caller passing the old raw
    # string shouldn't crash the whole run with a ValueError
    request = {'url': server + '/', 'method': 'GET', 'headers': {}, 'include': 'not-a-dict'}
    response = requester(request, {})
    assert response.status_code == 200


# -- stable_request(): rejected any Content-Type that wasn't text/html/
# json/xml, so a plain-text or unlabelled API response was treated as "not
# a webpage" and skipped outright. ---------------------------------------

def test_stable_request_accepts_html(server):
    assert stable_request(server + '/', {}) is not None


def test_stable_request_accepts_plain_text(server):
    assert stable_request(server + '/plain', {}) is not None


def test_stable_request_rejects_binary(server):
    assert stable_request(server + '/binary', {}) is None
