"""Bound account requests before parsing and protect sensitive HTTP responses."""

import asyncio

from starlette.datastructures import Headers, MutableHeaders
from starlette.responses import JSONResponse


class AccountSecurity:
    def __init__(self, app, *, origin: str, secure: bool):
        self.app, self.origin, self.secure = app, origin, secure

    async def __call__(self, scope, receive, send):
        if scope['type'] != 'http':
            return await self.app(scope, receive, send)
        path = scope['path']
        account = path.startswith('/api/v1/auth/') or path == '/api/v1/me'

        async def protected_send(message):
            if message['type'] == 'http.response.start':
                headers = MutableHeaders(scope=message)
                headers['X-Content-Type-Options'] = 'nosniff'
                headers['X-Frame-Options'] = 'DENY'
                headers['Referrer-Policy'] = 'strict-origin-when-cross-origin'
                if self.secure:
                    headers['Strict-Transport-Security'] = 'max-age=31536000'
                if account or path.startswith('/dev/'):
                    headers['Cache-Control'] = 'no-store'
                    headers['Pragma'] = 'no-cache'
            await send(message)

        async def reject(status, detail):
            await JSONResponse({'detail': detail}, status_code=status)(scope, receive, protected_send)

        if account and scope['method'] not in {'GET', 'HEAD', 'OPTIONS'}:
            headers = Headers(scope=scope)
            if headers.get('origin') != self.origin or headers.get('sec-fetch-site') == 'cross-site':
                return await reject(403, 'Request origin is not allowed')
            if path != '/api/v1/auth/logout':
                if headers.get('content-type', '').split(';')[0].strip().lower() != 'application/json':
                    return await reject(415, 'Use a JSON request')
            body = bytearray()
            try:
                async with asyncio.timeout(10):
                    while True:
                        message = await receive()
                        if message['type'] == 'http.disconnect':
                            return
                        body.extend(message.get('body', b''))
                        if len(body) > 4096:
                            return await reject(413, 'Invalid request size')
                        if not message.get('more_body', False):
                            break
            except TimeoutError:
                return await reject(408, 'Request timed out')
            delivered = False

            async def bounded_receive():
                nonlocal delivered
                if not delivered:
                    delivered = True
                    return {'type': 'http.request', 'body': bytes(body), 'more_body': False}
                return await receive()

            return await self.app(scope, bounded_receive, protected_send)
        await self.app(scope, receive, protected_send)
