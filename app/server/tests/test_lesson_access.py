from types import SimpleNamespace
from uuid import uuid4

import pytest
from fastapi import FastAPI, HTTPException, WebSocket
from fastapi.testclient import TestClient
from starlette.websockets import WebSocketDisconnect

from rahbar.lesson_access import LessonAccess, learner, session_principal

ORIGIN = "https://rahbar.example"


def application():
    app = FastAPI()

    def authenticate(request):
        if request.cookies.get("test") != "valid":
            raise HTTPException(401)
        return SimpleNamespace(account_id="student")

    app.state.lesson_auth = (ORIGIN, authenticate)
    app.add_middleware(LessonAccess)

    @app.get("/dev/{path:path}")
    async def read(path: str):
        return {"learner": learner.get()}

    @app.websocket("/dev/lecture/sessions/one/events")
    async def events(socket: WebSocket):
        await socket.accept()
        await socket.send_text(learner.get())
        await socket.close()

    return app


@pytest.mark.parametrize("path", ["lecture", "lecture/catalog", "lecture/preview", "lecture/asset",
                                  "assets/frame.jpg", "lesson-audio/file.wav", "lecture/sessions/one"])
def test_private_lesson_files(path):
    with TestClient(application()) as client:
        assert client.get("/dev/" + path).status_code == 401
        client.cookies.set("test", "valid")
        assert client.get("/dev/" + path).json() == {"learner": "student"}


def test_session_origin_and_socket():
    with TestClient(application()) as client:
        url = "/dev/lecture/sessions/one/events"
        valid = {"origin": ORIGIN}
        assert client.post("/dev/lecture/open", headers=valid).status_code == 401
        with pytest.raises(WebSocketDisconnect):
            with client.websocket_connect(url, headers=valid):
                pytest.fail("guest connected")
        client.cookies.set("test", "valid")
        assert client.post("/dev/lecture/open").status_code == 403
        with pytest.raises(WebSocketDisconnect):
            with client.websocket_connect(url, headers={"origin": "https://other.example"}):
                pytest.fail("invalid origin")
        with client.websocket_connect(url, headers=valid) as ws:
            assert ws.receive_text() == "student"


def test_session_identity_is_account_bound():
    sid = str(uuid4())
    assert session_principal(sid, "first") != session_principal(sid, "second")
    assert session_principal(sid, "first") != session_principal(sid, "")
