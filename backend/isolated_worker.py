"""One-shot ASGI request runner; stdout is reserved for the response envelope."""
import asyncio
import base64
import json
import os
import sys


async def run(payload):
    from backend.main import app
    body = base64.b64decode(payload['body'])
    messages = []
    received = False
    async def receive():
        nonlocal received
        if not received:
            received = True
            return {'type': 'http.request', 'body': body, 'more_body': False}
        await asyncio.Future()
    async def send(message):
        messages.append(message)
    path = payload['path']
    await app({'type':'http','asgi':{'version':'3.0','spec_version':'2.4'},
               'http_version':'1.1','method':'POST','scheme':'http','path':path,
               'raw_path':path.encode(),'root_path':'','query_string':payload['query'].encode(),
               'headers':[(b'content-type', b'application/json')],
               'client':('127.0.0.1',0),'server':('localhost',80)}, receive, send)
    start = next(m for m in messages if m['type']=='http.response.start')
    body = b''.join(m.get('body',b'') for m in messages if m['type']=='http.response.body')
    return {'status':start['status'],'body':base64.b64encode(body).decode()}


if __name__ == '__main__':
    os.environ['SMARTTOUR_PRODUCTION'] = '0'
    payload = json.load(sys.stdin)
    # Keep incidental library prints out of the response protocol.
    output = sys.stdout
    sys.stdout = sys.stderr
    result = asyncio.run(run(payload))
    print(json.dumps(result), file=output, flush=True)
