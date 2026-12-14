# Arjun

> An HTTP parameter discovery tool: sends a huge wordlist against an endpoint and reports which parameter names actually change the response.

![Python](https://img.shields.io/badge/-Python-3776AB?style=flat-square&logo=python&logoColor=white)
![Fork](https://img.shields.io/badge/-fork-B4232C?style=flat-square)
![CI](https://github.com/thecyberfarhan/Arjun/actions/workflows/tests.yml/badge.svg)

## At a glance

| | |
| --- | --- |
| **Kind** | Fork |
| **Status** | Active |
| **Language** | Python |
| **Requires** | Python 3.10+ |
| **License** | AGPL-3.0 |
| **Upstream** | s0md3v/Arjun |
| **Scope** | Authorized testing only |

## Why

Plenty of endpoints accept a parameter nobody documented: a debug flag, an old filter, an
`admin` switch left in from testing. Arjun finds those by sending a large wordlist of likely
names and watching for any response that looks different from the baseline. This fork keeps that
approach and fixes the parts where "look different" or "load the targets" quietly did the wrong
thing.

## What this shows

- Web and API testing: parameter discovery is a normal step before fuzzing or exploiting an
  endpoint, and this is a tool I run for it, not just read the code of.
- Finding bugs by reproducing them first, not guessing from a bug title: every fix below starts
  with a script that triggers the exact failure before any line of the fix is written. See
  [What changed](#what-changed).
- Tracing a crash back through the actual call chain (`--import burp.xml` → `importer()` →
  `requester()`) instead of patching the symptom at the point it happened to surface.

## Requirements

- Python 3.10 or newer (CI runs 3.10, 3.12 and 3.13; also run by hand on 3.13 and 3.14)
- `requests`, `dicttoxml`, `ratelimit` (see `requirements.txt`)
- Tried on: Arch Linux

## Install

### Arch Linux

```bash
sudo pacman -S --needed python python-pip git
git clone https://github.com/thecyberfarhan/Arjun.git
cd Arjun
python -m venv .venv && source .venv/bin/activate
pip install -r requirements.txt
pip install -e .
```

### Kali Linux, Parrot OS

```bash
sudo apt update && sudo apt install -y python3 python3-pip python3-venv git
git clone https://github.com/thecyberfarhan/Arjun.git
cd Arjun
python3 -m venv .venv && source .venv/bin/activate
pip install -r requirements.txt
pip install -e .
```

Check it worked:

```bash
arjun -h
```

The virtual environment only needs activating in the shell you use it from. Run `deactivate`, or
open a new terminal, to leave it.

## Usage

### Scan one URL

```bash
arjun -u https://example.com/api/userinfo
```

Sends the default wordlist (25,890 names) against the URL and prints any parameter that changes
the response.

### Scan a list of URLs

```bash
arjun -i urls.txt -oT found.txt
```

One URL per line. `-oT` writes `url?param=value` for every parameter found, one per line.

### Replay captured requests from Burp

```bash
arjun -i export.xml -oJ found.json
```

Imports every request Burp exported as XML, including its captured body, and tests each one.

### Send data in every request

```bash
arjun -u https://example.com/api/search -m JSON --include '{"q": "test"}'
```

Keeps `q` present on every probe, for an endpoint that 400s without it.

### Through Burp or another proxy

```bash
arjun -u https://example.com --headers "Cookie: SESSION=abc123"
```

### Use a smaller, faster wordlist

```bash
arjun -u https://example.com -w my_params.txt -t 10
```

## Options

| Flag | What it does | Default |
| --- | --- | --- |
| `-u URL` | Target URL | none |
| `-i [FILE]` | Import targets: URL list, raw request, or Burp XML export | none |
| `-o`, `-oJ FILE` | Write findings as JSON | off |
| `-oT FILE` | Write findings as plain text (`url?param=value`) | off |
| `-oB [HOST:PORT]` | Send findings to Burp's proxy | off |
| `-w FILE` | Wordlist of parameter names | bundled 25,890-name list |
| `-m METHOD` | `GET`, `POST`, `JSON` or `XML` | `GET` |
| `-t N` | Concurrent threads | `5` |
| `-d SECONDS` | Delay between requests | `0` |
| `-T SECONDS` | Per-request timeout | `15` |
| `-c N` | Parameters sent per request (chunk size) | auto |
| `-q` | Quiet mode | off |
| `--rate-limit N` | Max requests per second | `9999` |
| `--headers [HEADERS]` | Extra request headers | browser-style defaults |
| `--include DATA` | JSON object or query string sent with every request | none |
| `--stable` | Prefer reliability over speed on a flaky target | off |
| `--disable-redirects` | Don't follow redirects | off |
| `--casing STYLE` | Parameter casing: `like_this`, `likeThis`, `likethis` | `like_this` |
| `--passive [SOURCE]` | Pull extra names from Wayback, CommonCrawl, OTX | off |

## Example output

Against a local test server with a hidden `secret_admin_flag` parameter:

```text
[*] Scanning 0/1: http://127.0.0.1:33225/
[*] Probing the target for stability
[*] Analysing HTTP response for anomalies
[*] Logicforcing the URL endpoint
[✓] parameter detected: secret_admin_flag, based on: body length
[+] Parameters found: secret_admin_flag
```

`-oJ` for the same run:

```json
{
    "http://127.0.0.1:33225/": {
        "headers": { "...": "..." },
        "method": "GET",
        "params": ["secret_admin_flag"]
    }
}
```

## How it works

Arjun first probes the target to get a baseline response, then sends the wordlist in chunks
(binary-search style, narrowing on the chunk that changed something) rather than one parameter
per request, so it can go through tens of thousands of names in a small number of requests. A
chunk is flagged if the response's status code, headers, body length, or reflected text differ
from the baseline; flagged chunks are split and retested until a single parameter is isolated.

## Comparison

| | Upstream `s0md3v/Arjun` | This fork |
| --- | --- | --- |
| `--import` on a file with a leading blank line or comment | Returns no targets, silently | Skips blank lines and finds the real format |
| `-i urls.txt --include '...'` | `--include` is silently ignored (wrong dict key) | Applied to every request |
| `-i export.xml` (Burp) on a request with a body | Crashes: `ValueError: dictionary update sequence element #0 has length 1; 2 is required` | Body is parsed into parameters and sent normally |
| `--include 'a=1&flag&b=2'` | The stray `flag` token wipes `a` and `b` too; `--include` becomes `{}` | Only the bad token is skipped |
| Requests that rely on `requester()`'s default payload | A mutable default dict is shared and mutated across every call that omits it | Each call starts from a clean dict |
| A target that replies with `text/plain` or no Content-Type | Rejected as "not a webpage" | Accepted; only binary/media Content-Types are rejected |
| A hidden parameter on a page with a nonce, CSRF token or timestamp | Missed: dynamic pages are only compared by line count | Found by comparing the words in the visible text, ignoring tokens with digits |
| Automated tests | None | 20 tests, including end-to-end scans of real-behaving pages, run in CI |

## What changed

### Fixed: `--import` silently returning nothing on a leading blank line

`importer()` picked an import format by reading lines one at a time and returning `[]`
unconditionally as soon as a line didn't start with `<?xml`, `http(s)://`, `GET` or `POST` — including
a blank line, which real target-list files often start with. Reproduced with a two-URL file that
had one leading blank line: `importer()` returned `[]` for it and a plain list of the same two
URLs with no leading blank line correctly returned two requests. Blank lines are now skipped
before the format is checked; a genuinely unrecognised first line still returns `[]`.

### Fixed: `--include` ignored for `-i urls.txt` imports

`urls_import()` built each request dict with the key `'data'`, but `requester()` only ever reads
`request['include']`. Every `--include` value passed alongside `-i urls.txt` was silently dropped;
only single-URL (`-u`) scans actually used it. The key is now `'include'`, parsed through the same
`parse_params()` used everywhere else.

### Fixed: `-i export.xml` crashing on any captured request with a body

`burp_import()` took the raw captured HTTP request body (a string like `username=admin&password=secret`)
and stored it directly as `request['include']`. `requester()` then calls
`payload.update(request['include'])` on it, and `dict.update()` on a string iterates its
characters — each a length-1 string — and raises
`ValueError: dictionary update sequence element #0 has length 1; 2 is required`. Reproduced by
importing a one-item Burp XML export with a POST body: the import crashed before a single request
was sent. The body is now parsed into a parameter dict before being stored.

### Fixed: a bad `--include` token silently discarding everything parsed before it

The query-string branch of `get_params()` built up `params` one `&`-separated token at a time, and
on any token without an `=` (a bare flag, or a stray trailing `&`) it caught the resulting
`IndexError` by resetting `params = {}` — discarding every parameter already parsed, not just the
bad token. Reproduced with `a=1&b=2&flag&c=3`: upstream returns `{'c': '3'}`, losing `a` and `b`.
This parsing logic moved into a new `arjun/core/parsing.py` (shared by `utils.py` and
`importer.py`, which needed it too) and now skips only the one malformed token.

### Fixed: `requester()`'s mutable default argument

`def requester(request, payload={})` evaluates `{}` once, at import time, and every call that
omits `payload` reuses and mutates that same dict via `payload.update(...)`. No current call site
omits it, but it's a real foot-gun for anyone using `requester()` as a library function (which the
new test suite does) or for a future call site that relies on the default. `payload` is now
`None` by default, with a fresh dict created per call. `payload.update()` is also now guarded to
only run when `include` is actually a dict, so a caller that still hands it a raw string gets
ignored instead of crashing.

### Fixed: legitimate non-HTML/JSON/XML targets rejected as "not a webpage"

`stable_request()` only accepted a response whose `Content-Type` contained `text`, `html`, `json`
or `xml`, rejecting everything else outright — including `text/plain`, a missing `Content-Type`
header, or `application/x-www-form-urlencoded`, all of which real APIs return. This is now a
blocklist of actually-binary types (`image/`, `video/`, `audio/`, `font/`, `application/pdf`,
`application/zip`, `application/octet-stream` and a few others) instead of an allowlist, so an
unusual-but-text target is scanned instead of skipped.

### Fixed: hidden parameters on dynamic pages were missed

When two identical requests return different bodies (a nonce, a CSRF token, a timestamp, which is
most real pages), upstream falls back to comparing the number of lines. A parameter that adds or
removes content on the same line, like an admin panel appearing in a one-line template, changes
nothing it looks at, so it was never reported. Reproduced with a page carrying a random nonce and
timestamp where `?admin` adds a panel: upstream found nothing. The fork also compares the words in
the visible text, ignoring any token that contains a digit (nonces, ids, timestamps): a new word or
a missing word is an anomaly. If a page's words change on every request by themselves (a rotating
quote), Arjun's own random-parameter check switches this comparison off, so it does not create
false positives there.

## Testing

```bash
pip install -r requirements.txt pytest
pytest -q
```

20 tests. A local HTTP server backs the `requester()`/`stable_request()` tests; the importer and
parsing tests use real file fixtures (including a Burp-XML-shaped one) with no network access.
Six end-to-end tests run `python -m arjun` against a local site and check the exact parameters
reported: a reflected parameter, a hidden one on a page with a nonce and timestamp, a JSON body
parameter, one that only changes the status code, and two dynamic pages with nothing hidden that
must report nothing.
GitHub Actions runs them on Python 3.10, 3.12 and 3.13.

## Limitations

- Still a wordlist-based tool: a parameter not in `-w`'s list (or `--passive`'s sources) won't be
  found.
- Anomaly detection compares status code, headers, body length, visible words and reflected text; a parameter
  that changes something else (a side effect with no visible response difference) won't be
  caught.
- `--rate-limit`'s ceiling is read once, at import time, from the CLI argument — it can't be
  changed after the process starts.

## Responsible use

Only scan targets you own or have written permission to test. Arjun sends a large number of
requests per target; `--rate-limit`, `--stable` and `-d` exist to keep that polite.

## Credits

Built on [s0md3v/Arjun](https://github.com/s0md3v/Arjun) by Somdev Sangwan and contributors.
Upstream's wordlist, anomaly-detection approach and chunking strategy are theirs. The fixes and
tests above are in this fork.

## License

AGPL-3.0, the same as upstream. See [LICENSE](LICENSE).
