# -*- coding: utf-8 -*-
import json
import urllib.error
import urllib.request

DEFAULT_HTTP_HEADERS = {
    'User-Agent': 'SEDANA-Rossignol-WA/1.0 (+https://sedana.tg)',
    'Accept': 'application/json',
}


def http_request(url, method='GET', payload=None, headers=None, timeout=30):
    data = None
    if payload is not None:
        data = json.dumps(payload).encode('utf-8')
    req_headers = dict(DEFAULT_HTTP_HEADERS)
    if headers:
        req_headers.update(headers)
    if data is not None and 'Content-Type' not in req_headers:
        req_headers['Content-Type'] = 'application/json'

    req = urllib.request.Request(url, data=data, headers=req_headers, method=method)
    try:
        with urllib.request.urlopen(req, timeout=timeout) as resp:
            body = resp.read().decode('utf-8')
            return resp.status, body
    except urllib.error.HTTPError as exc:
        body = exc.read().decode('utf-8', errors='replace')
        return exc.code, body