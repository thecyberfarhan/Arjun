#### Fork changes
- Fixed hidden parameters being missed on dynamic pages (nonce, CSRF token, timestamp): visible words are now compared, ignoring tokens with digits
- Added end-to-end scenario tests
- Fixed `--import` silently returning no targets when the file had a leading blank line or comment
- Fixed `--include` being ignored for `-i urls.txt` imports (wrong dict key)
- Fixed `-i burp.xml` crashing with `ValueError: dictionary update sequence element #0 has length 1; 2 is required` on any captured request with a body
- Fixed a stray `&`/bare flag in `--include` silently discarding every parameter already parsed
- Fixed `requester()`'s mutable default argument leaking parameters between unrelated requests
- Fixed the target-probe rejecting legitimate APIs that don't reply with `text/`, `html`, `json` or `xml` Content-Type
- Added a pytest suite and GitHub Actions CI
- Added `requirements.txt`

#### upstream
See [s0md3v/Arjun](https://github.com/s0md3v/Arjun) for the original project's history.
