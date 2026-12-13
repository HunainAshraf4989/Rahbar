import asyncio

import pytest
from fastapi import FastAPI, Request
from fastapi.testclient import TestClient
from rahbar.account_security import AccountSecurity

ORIGIN = 'https://rahbar.example'


def application():
    app = FastAPI()
    app.add_middleware(AccountSecurity, origin=ORIGIN, secure=True)

    @app.post('/api/v1/auth/login')
    async def login(request: Request):
        return await request.json()

    @app.get('/api/v1/me')
    def me():
        return {'authenticated': False}

    return app


@pytest.mark.parametrize('origin', [None, 'https://evil.example'])
def test_cross_origin_rejected_before_parsing(origin):
    headers = {'origin': origin} if origin else {}
    response = TestClient(application()).post('/api/v1/auth/login', content='invalid', headers=headers)
    assert response.status_code == 403
    assert response.headers['cache-control'] == 'no-store'


def test_json_only_and_response_protection():
    client = TestClient(application())
    assert client.post('/api/v1/auth/login', data={'password': 'secret'},
                       headers={'origin': ORIGIN}).status_code == 415
    response = client.get('/api/v1/me')
    assert response.headers['x-frame-options'] == 'DENY'
    assert response.headers['x-content-type-options'] == 'nosniff'
    assert response.headers['strict-transport-security'] == 'max-age=31536000'
    assert response.headers['cache-control'] == 'no-store'


def test_normal_json_reaches_handler():
    response = TestClient(application()).post('/api/v1/auth/login', json={'email': 'test@example.com'},
                                              headers={'origin': ORIGIN})
    assert response.status_code == 200
    assert response.json() == {'email': 'test@example.com'}


@pytest.mark.parametrize('declared', [None, b'2'])
def test_actual_stream_size_is_bounded_even_without_truthful_length(declared):
    async def run():
        called = False

        async def downstream(scope, receive, send):
            nonlocal called
            called = True

        headers = [(b'origin', ORIGIN.encode()), (b'content-type', b'application/json')]
        if declared:
            headers.append((b'content-length', declared))
        scope = {'type': 'http', 'method': 'POST', 'path': '/api/v1/auth/login', 'headers': headers}
        chunks = iter([{'type': 'http.request', 'body': b'x' * 3000, 'more_body': True},
                       {'type': 'http.request', 'body': b'x' * 2000, 'more_body': False}])
        sent = []

        async def receive():
            return next(chunks)

        async def send(message):
            sent.append(message)

        await AccountSecurity(downstream, origin=ORIGIN, secure=True)(scope, receive, send)
        assert not called
        assert sent[0]['status'] == 413

    asyncio.run(run())
