"""Streaming consultant tests (POST .../consultant/messages/stream). OpenAI is a fake streaming client: no network, no cost."""

import json
import threading
import time
from types import SimpleNamespace

import pytest

from app.main import app
from app.routes import consultant
from app.routes.consultant import DAILY_MESSAGE_CAP, get_openai
from tests.conftest import needs_supabase
from tests.test_geometry import VALID

pytestmark = needs_supabase

FRIENDLY = "The design consultant could not answer. Please try again."


def delta(text):
    return SimpleNamespace(type="response.output_text.delta", delta=text)


DONE = SimpleNamespace(type="response.completed")


class FakeStream:
    """Iterates the scripted events. An Exception in the script is raised at that point."""

    def __init__(self, events, pause=0.0):
        self.events = events
        self.pause = pause
        self.closed = False
        self.consumed = 0

    def __iter__(self):
        for event in self.events:
            if self.pause:
                time.sleep(self.pause)
            self.consumed += 1
            if isinstance(event, Exception):
                raise event
            yield event

    def close(self):
        self.closed = True


class FakeStreamingOpenAI:
    def __init__(self):
        self.calls = []
        self.streams = []
        self.script = [delta("Try "), delta("warm "), delta("oak floors."), DONE]
        self.fail_on_create = False
        self.pause = 0.0
        self.responses = SimpleNamespace(create=self._create)

    def _create(self, **kwargs):
        self.calls.append(kwargs)
        if self.fail_on_create:
            raise RuntimeError("secret-create-failure")
        stream = FakeStream(list(self.script), self.pause)
        self.streams.append(stream)
        return stream


@pytest.fixture()
def fake():
    client = FakeStreamingOpenAI()
    app.dependency_overrides[get_openai] = lambda: client
    yield client
    app.dependency_overrides.pop(get_openai, None)


@pytest.fixture(scope="module")
def world(api, make_user):
    designer, client, stranger, designer_b = (make_user(p) for p in ("sd", "sc", "sc2", "sdb"))
    studio = api.post("/v1/studios", json={"name": "Stream Studio"}, headers=designer.headers).json()["data"]
    api.post("/v1/studios", json={"name": "Stream Studio B"}, headers=designer_b.headers)
    body = {"studio_id": studio["id"], "name": "Streamed", "property_type": "existing"}
    mine = api.post("/v1/projects", json=body, headers=client.headers).json()["data"]
    api.post(f"/v1/projects/{mine['id']}/versions", json={"label": "p", "geometry": VALID}, headers=client.headers)
    api.put(f"/v1/projects/{mine['id']}/brief", json={"styles": ["japandi"], "needs": "lots of storage"}, headers=client.headers)
    return SimpleNamespace(studio=studio, client=client, stranger=stranger, designer_b=designer_b, mine=mine)


def stream_url(project):
    return f"/v1/projects/{project['id']}/consultant/messages/stream"


def list_url(project):
    return f"/v1/projects/{project['id']}/consultant/messages"


def events(response):
    """Parses an SSE body into [(event, data)]."""
    out = []
    for frame in response.text.split("\n\n"):
        if not frame.strip():
            continue
        fields = dict(line.split(": ", 1) for line in frame.split("\n"))
        out.append((fields["event"], json.loads(fields["data"])))
    return out


def thread(api, project, user):
    return api.get(list_url(project), headers=user.headers).json()["data"]


def fresh_project(api, make_user, studio, prefix):
    user = make_user(prefix)
    body = {"studio_id": studio["id"], "name": "Fresh", "property_type": "existing"}
    project = api.post("/v1/projects", json=body, headers=user.headers).json()["data"]
    return user, project


def fill_to(admin, api, fake, project, user, count):
    """Makes the user's conversation exist, then pads its user messages to `count`."""
    assert api.post(stream_url(project), json={"message": "first"}, headers=user.headers).status_code == 200
    convo = admin.table("ai_conversations").select("id").eq("project_id", project["id"]).execute().data[0]["id"]
    have = len(admin.table("ai_messages").select("id").eq("conversation_id", convo).eq("role", "user").execute().data)
    if count > have:
        admin.table("ai_messages").insert([{"conversation_id": convo, "role": "user", "content": "filler"}] * (count - have)).execute()
    fake.calls.clear()
    return convo


# ---- happy path ----------------------------------------------------------------------------------------


def test_deltas_arrive_in_order_and_full_reply_is_stored(api, world, fake):
    response = api.post(stream_url(world.mine), json={"message": "What floor suits my flat?"}, headers=world.client.headers)
    assert response.status_code == 200
    assert response.headers["content-type"].startswith("text/event-stream")
    assert response.headers["cache-control"] == "no-store"
    assert response.headers["x-accel-buffering"] == "no"

    got = events(response)
    assert [name for name, _ in got] == ["delta", "delta", "delta", "done"]
    assert "".join(data["text"] for name, data in got if name == "delta") == "Try warm oak floors."
    done = got[-1][1]["messages"]
    assert [m["role"] for m in done] == ["user", "assistant"]
    assert done[0]["content"] == "What floor suits my flat?" and done[1]["content"] == "Try warm oak floors."
    assert all(m["created_at"] for m in done)

    call = fake.calls[0]
    assert call["stream"] is True and call["timeout"] <= 30 and call["store"] is False
    sent = str(call["input"]) + call["instructions"]
    assert "japandi" in sent and "lots of storage" in sent
    assert fake.streams[0].closed

    shown = thread(api, world.mine, world.client)
    assert [m["content"] for m in shown[-2:]] == ["What floor suits my flat?", "Try warm oak floors."]


def test_history_is_shared_with_the_plain_endpoint(api, world, fake):
    api.post(stream_url(world.mine), json={"message": "And the walls?"}, headers=world.client.headers)
    history = [item["content"] for item in fake.calls[-1]["input"]]
    assert "What floor suits my flat?" in history and "Try warm oak floors." in history and history[-1] == "And the walls?"


def test_markup_in_deltas_is_returned_unchanged_as_data(api, world, fake):
    markup = '<img src=x onerror=alert(1)>\n<script>alert("x")</script> & "quotes"'
    fake.script = [delta(markup[:10]), delta(markup[10:]), DONE]
    got = events(api.post(stream_url(world.mine), json={"message": "markup"}, headers=world.client.headers))
    assert "".join(d["text"] for n, d in got if n == "delta") == markup
    assert got[-1][1]["messages"][1]["content"] == markup


def test_other_event_types_are_ignored(api, world, fake):
    fake.script = [SimpleNamespace(type="response.created"), delta("Hi"), SimpleNamespace(type="response.output_text.done"), DONE]
    got = events(api.post(stream_url(world.mine), json={"message": "noise"}, headers=world.client.headers))
    assert [n for n, _ in got] == ["delta", "done"]


def test_incomplete_response_keeps_its_text(api, world, fake):
    fake.script = [delta("Cut short"), SimpleNamespace(type="response.incomplete")]
    got = events(api.post(stream_url(world.mine), json={"message": "long one"}, headers=world.client.headers))
    assert got[-1][0] == "done" and got[-1][1]["messages"][1]["content"] == "Cut short"


def test_reply_over_8000_characters_is_cut(api, world, fake):
    fake.script = [delta("a" * 5000), delta("b" * 5000), DONE]
    got = events(api.post(stream_url(world.mine), json={"message": "very long"}, headers=world.client.headers))
    stored = got[-1][1]["messages"][1]["content"]
    assert len(stored) == 8000 and stored == "a" * 5000 + "b" * 3000
    assert thread(api, world.mine, world.client)[-1]["content"] == stored


def test_longest_message_is_accepted(api, world, fake):
    assert api.post(stream_url(world.mine), json={"message": "x" * 2000}, headers=world.client.headers).status_code == 200


# ---- failures inside the stream ------------------------------------------------------------------------


@pytest.mark.parametrize(
    "script",
    [
        [],
        [DONE],
        [delta("   "), DONE],
        [delta("Half an ans"), RuntimeError("secret-boom")],
        [delta("Half"), SimpleNamespace(type="response.failed")],
        [SimpleNamespace(type="error", message="secret-upstream")],
    ],
    ids=["no-events", "empty", "blank", "exception", "failed", "error-event"],
)
def test_failure_or_empty_reply_sends_error_and_keeps_the_slot(api, world, fake, script):
    before = thread(api, world.mine, world.client)
    fake.script = script
    response = api.post(stream_url(world.mine), json={"message": "will fail"}, headers=world.client.headers)
    assert response.status_code == 200
    got = events(response)
    assert got[-1] == ("error", {"message": FRIENDLY})
    assert "done" not in [n for n, _ in got]
    assert "secret" not in response.text
    assert fake.streams[-1].closed
    after = thread(api, world.mine, world.client)
    # The question stays (its slot is used, the call may have been billed); no assistant text is stored.
    assert [m["role"] for m in after] == [m["role"] for m in before] + ["user"]
    assert after[-1]["content"] == "will fail"


def test_failure_before_the_stream_starts_is_502(api, world, fake):
    fake.fail_on_create = True
    response = api.post(stream_url(world.mine), json={"message": "no stream"}, headers=world.client.headers)
    assert response.status_code == 502 and response.json()["error"] == FRIENDLY
    assert "secret" not in response.text
    last = thread(api, world.mine, world.client)[-1]
    assert (last["role"], last["content"]) == ("user", "no stream")


def test_overall_time_limit_ends_the_stream(api, world, fake, monkeypatch):
    monkeypatch.setattr(consultant, "TIMEOUT_SECONDS", 0.05)
    fake.pause = 0.03
    fake.script = [delta("a"), delta("b"), delta("c"), delta("d"), DONE]
    response = api.post(stream_url(world.mine), json={"message": "slow"}, headers=world.client.headers)
    got = events(response)
    assert got[-1] == ("error", {"message": FRIENDLY})
    assert fake.streams[-1].closed and fake.streams[-1].consumed < 5
    assert fake.calls[-1]["timeout"] == 0.05


def test_disconnect_saves_partial_text_and_closes_the_stream(api, world, fake, admin):
    convo = admin.table("ai_conversations").select("id").eq("project_id", world.mine["id"]).execute().data[0]["id"]
    stream = FakeStream([delta("Partial "), delta("answer"), delta(" never sent"), DONE])
    saved = []
    gen = consultant._reply_events(stream, convo, "q", time.monotonic() + 30, lambda: saved.append(True))
    assert next(gen).startswith("event: delta")
    assert next(gen).startswith("event: delta")
    gen.close()  # what the server does when the browser goes away
    assert stream.closed and saved == [True]
    last = admin.table("ai_messages").select("role, content").eq("conversation_id", convo).order("id", desc=True).limit(1).execute().data[0]
    assert last == {"role": "assistant", "content": "Partial answer"}


def test_disconnect_before_any_text_stores_nothing(api, world, fake, admin):
    convo = admin.table("ai_conversations").select("id").eq("project_id", world.mine["id"]).execute().data[0]["id"]
    count = lambda: len(admin.table("ai_messages").select("id").eq("conversation_id", convo).execute().data)  # noqa: E731
    before = count()
    stream = FakeStream([delta("   "), delta("text"), DONE])
    gen = consultant._reply_events(stream, convo, "q", time.monotonic() + 30, lambda: None)
    next(gen)
    gen.close()
    assert stream.closed and count() == before


# ---- checks before the stream: plain JSON errors -------------------------------------------------------


def test_strangers_and_signed_out_get_json_errors(api, world, fake):
    for stranger in (world.stranger, world.designer_b):
        response = api.post(stream_url(world.mine), json={"message": "hi"}, headers=stranger.headers)
        assert response.status_code == 404 and response.headers["content-type"].startswith("application/json")
    assert api.post(stream_url(world.mine), json={"message": "hi"}, headers={}).status_code == 401
    assert fake.calls == []


def test_project_of_another_studio_is_404(api, world, make_user, fake):
    owner_b = make_user("sob")
    studio_b = api.post("/v1/studios", json={"name": "Other"}, headers=owner_b.headers).json()["data"]
    body = {"studio_id": studio_b["id"], "name": "B", "property_type": "existing"}
    other = api.post("/v1/projects", json=body, headers=owner_b.headers).json()["data"]
    assert api.post(stream_url(other), json={"message": "hi"}, headers=world.client.headers).status_code == 404
    assert fake.calls == []


@pytest.mark.parametrize("payload", [{"message": ""}, {"message": "   "}, {"message": "x" * 2001}, {"message": None},
                                     {"message": 5}, {}, {"message": "hi", "extra": 1}])  # fmt: skip
def test_invalid_body_is_422(api, world, fake, payload):
    response = api.post(stream_url(world.mine), json=payload, headers=world.client.headers)
    assert response.status_code == 422 and fake.calls == []


def test_malformed_json_is_422(api, world, fake):
    headers = {**world.client.headers, "Content-Type": "application/json"}
    assert api.post(stream_url(world.mine), content=b'{"message": ', headers=headers).status_code == 422
    assert fake.calls == []


def test_unconfigured_assistant_is_503(api, world):
    app.dependency_overrides[get_openai] = lambda: None
    try:
        response = api.post(stream_url(world.mine), json={"message": "hi"}, headers=world.client.headers)
        assert response.status_code == 503 and response.headers["content-type"].startswith("application/json")
    finally:
        app.dependency_overrides.pop(get_openai, None)


def test_suspended_studio_blocks_the_stream(api, world, fake, admin):
    admin.table("studios").update({"status": "suspended"}).eq("id", world.studio["id"]).execute()
    try:
        assert api.post(stream_url(world.mine), json={"message": "hi"}, headers=world.client.headers).status_code == 403
    finally:
        admin.table("studios").update({"status": "active"}).eq("id", world.studio["id"]).execute()
    assert fake.calls == []


def test_daily_cap_is_429_before_any_stream(api, world, fake, admin, make_user):
    user, project = fresh_project(api, make_user, world.studio, "scap")
    fill_to(admin, api, fake, project, user, DAILY_MESSAGE_CAP)
    response = api.post(stream_url(project), json={"message": "one too many"}, headers=user.headers)
    assert response.status_code == 429 and response.headers["content-type"].startswith("application/json")
    assert fake.calls == []


def test_two_concurrent_streams_near_the_cap_only_one_passes(api, world, fake, admin, make_user):
    user, project = fresh_project(api, make_user, world.studio, "sconc")
    fill_to(admin, api, fake, project, user, DAILY_MESSAGE_CAP - 1)
    fake.pause = 0.05
    gate = threading.Barrier(2)
    codes = []

    def send(text):
        gate.wait()
        codes.append(api.post(stream_url(project), json={"message": text}, headers=user.headers).status_code)

    workers = [threading.Thread(target=send, args=(f"race {i}",)) for i in range(2)]
    for worker in workers:
        worker.start()
    for worker in workers:
        worker.join(timeout=30)
    assert sorted(codes) == [200, 429]
    assert len(fake.calls) == 1


# ---- review fixes: stalled upstream, audit failure, disconnect through the ASGI app ----------------------


class StalledStream(FakeStream):
    """Sends one delta, then hangs until closed (as a stalled upstream read would), then fails like a closed socket."""

    def __init__(self, events):
        super().__init__(events)
        self.released = threading.Event()

    def __iter__(self):
        yield from self.events
        self.released.wait(10)
        raise RuntimeError("stream closed")

    def close(self):
        self.closed = True
        self.released.set()


def test_stalled_upstream_is_cut_at_the_deadline(world, admin):
    convo = admin.table("ai_conversations").select("id").eq("project_id", world.mine["id"]).execute().data[0]["id"]
    count = lambda: len(admin.table("ai_messages").select("id").eq("conversation_id", convo).execute().data)  # noqa: E731
    before = count()
    stream = StalledStream([delta("Half")])
    started = time.monotonic()
    frames = list(consultant._reply_events(stream, convo, "q", time.monotonic() + 0.3, lambda: None))
    assert time.monotonic() - started < 5
    assert frames[-1] == f'event: error\ndata: {json.dumps({"message": FRIENDLY})}\n\n'
    assert stream.closed and count() == before  # an error stores no answer


def test_audit_failure_still_sends_done(world, admin):
    convo = admin.table("ai_conversations").select("id").eq("project_id", world.mine["id"]).execute().data[0]["id"]

    def broken_audit():
        raise RuntimeError("secret-audit")

    frames = list(consultant._reply_events(FakeStream([delta("Fine"), DONE]), convo, "q", time.monotonic() + 30, broken_audit))
    assert frames[-1].startswith("event: done") and "secret" not in "".join(frames)


def test_disconnect_through_the_app_closes_upstream_and_keeps_partial_text(api, world, fake, admin):
    """Drives the real ASGI stack: the client goes away after the first delta reaches it."""
    import asyncio

    fake.pause = 0.2
    fake.script = [delta("Partial"), delta(" more"), delta(" text"), delta(" never"), delta(" sent"), DONE]
    body = json.dumps({"message": "goodbye"}).encode()
    scope = {
        "type": "http", "asgi": {"version": "3.0", "spec_version": "2.0"}, "http_version": "1.1", "method": "POST",
        "scheme": "http", "path": stream_url(world.mine), "raw_path": stream_url(world.mine).encode(), "query_string": b"",
        "root_path": "", "server": ("testserver", 80), "client": ("127.0.0.1", 1234),
        "headers": [(b"host", b"testserver"), (b"content-type", b"application/json"), (b"content-length", str(len(body)).encode()),
                    (b"authorization", world.client.headers["Authorization"].encode())],
    }  # fmt: skip
    received = []

    async def run():
        first_delta = asyncio.Event()
        requested = False

        async def receive():
            nonlocal requested
            if not requested:
                requested = True
                return {"type": "http.request", "body": body, "more_body": False}
            await first_delta.wait()
            return {"type": "http.disconnect"}

        async def send(message):
            received.append(message)
            if message["type"] == "http.response.body" and b"event: delta" in message.get("body", b""):
                first_delta.set()

        await asyncio.wait_for(app(scope, receive, send), 20)

    asyncio.run(run())
    assert received[0]["status"] == 200
    stream = fake.streams[-1]
    assert stream.closed and stream.consumed < len(fake.script)
    last = thread(api, world.mine, world.client)[-1]
    assert last["role"] == "assistant" and last["content"].startswith("Partial") and "never" not in last["content"]


def test_response_cancelled_before_the_body_still_closes_upstream():
    """The browser is gone before the first frame: the reply generator never starts, the OpenAI stream is still closed."""
    import asyncio

    from starlette.requests import ClientDisconnect

    stream = FakeStream([delta("never read"), DONE])
    started = []

    def events():
        started.append(True)
        yield from consultant._reply_events(stream, "unused", "q", time.monotonic() + 30, lambda: None)

    async def receive():
        return {"type": "http.disconnect"}

    async def send(message):
        raise OSError("client gone")

    response = consultant._EventStream(events(), stream)
    scope = {"type": "http", "asgi": {"version": "3.0", "spec_version": "2.4"}}
    with pytest.raises(ClientDisconnect):
        asyncio.run(response(scope, receive, send))
    assert stream.closed and started == []
