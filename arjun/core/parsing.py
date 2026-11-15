import json


def parse_params(include):
    """
    turns a JSON object or a query string into a parameter dict
    accepts either a str (to parse) or a dict (returned as-is)
    returns dict
    """
    if isinstance(include, dict):
        return include
    params = {}
    if not include:
        return params
    include = str(include)
    if include.startswith('{'):
        try:
            params = json.loads(include.replace('\'', '"'))
            if type(params) != dict:
                return {}
            return params
        except json.decoder.JSONDecodeError:
            return {}
    cleaned = include.split('?')[-1]
    for part in cleaned.split('&'):
        if not part:
            continue
        each = part.split('=', 1)
        # a token without '=' (e.g. a bare flag, or a stray '&') is skipped on
        # its own instead of discarding every parameter already parsed
        if len(each) == 2:
            params[each[0]] = each[1]
    return params
