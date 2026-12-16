"""No live credentials, disk uploads or payable requests in these tests."""

import asyncio
import base64
import json
import traceback
from io import BytesIO
from unittest.mock import AsyncMock, MagicMock

import aiohttp
import pytest
import pytest_asyncio
from app.services.providers.minimax_provider import h3, h3_media
from PIL import Image

pytestmark = pytest.mark.asyncio
API = "https://api.minimax.cn"
QUOTA = API + "/backend/account/token_plan/remains_percent"
CREATE = API + "/v2/video_generation"
QUERY = API + "/v2/query/video_generation/42401"
CDN = "https://cdn.hailuoai.com/out.mp4?sig=private%2Bpart%3D"
MP4 = b"\x00\x00\x00\x18ftypisom" + b"0123" * 72000
SECRET = "mock-subscription"


def response(data=None, status=200, video=b""):
    result = MagicMock(spec=aiohttp.ClientResponse)
    result.status = status
    result.json = AsyncMock(return_value=data)
    result.wait_for_close = AsyncMock()
    result.content_length = len(video)
    result.content = aiohttp.StreamReader(MagicMock(), limit=65536)
    result.content.feed_data(video)
    result.content.feed_eof()
    return result


def plan(**changes):
    pool = {
        "model_name": "general",
        "current_interval_status": 2,
        "current_weekly_status": 1,
        "current_weekly_used_percent": "19.5%",
        "current_weekly_total_percent": "100%",
        **changes,
    }
    return {"base_resp": {"status_code": 0}, "model_remains": [pool]}


def task(status="succeeded", url=CDN):
    return response(
        {"task": {"id": "42401", "status": status, "content": {"url": url}}}
    )


def picture(fmt="PNG", size=(512, 288)):
    output = BytesIO()
    Image.new("RGB", size).save(output, fmt)
    return output.getvalue()


@pytest_asyncio.fixture
async def client(monkeypatch):
    request = AsyncMock()
    monkeypatch.setattr(aiohttp.ClientSession, "_request", request)
    provider = h3.H3Provider(SECRET)
    try:
        yield provider, request
    finally:
        await provider.close()
        if provider._session:
            assert provider._session.closed


@pytest.mark.parametrize("fmt,seconds", [("PNG", 4), ("JPEG", 9), ("WEBP", 15)])
async def test_h3_reference_payload(client, fmt, seconds):
    provider, request = client
    request.side_effect = [response(plan()), response({"task_id": "42401"})]
    raw = picture(fmt)
    assert await provider.submit("推镜", raw, seconds) == "42401"
    check, create = request.await_args_list
    assert check.args == ("GET", QUOTA)
    assert create.args == ("POST", CREATE)
    for call in [check, create]:
        assert call.kwargs["allow_redirects"] is False
        assert call.kwargs["headers"] == {
            "Authorization": f"Bearer {SECRET}",
            "Content-Type": "application/json",
        }
    encoded = base64.b64encode(raw).decode()
    assert json.loads(create.kwargs["data"]) == {
        "model": "MiniMax-H3",
        "duration": seconds,
        "resolution": "768P",
        "generate_audio": False,
        "ratio": "16:9",
        "content": [
            {"type": "text", "text": "推镜"},
            {
                "type": "image_url",
                "role": "reference_image",
                "image_url": {"url": f"data:image/{fmt.lower()};base64,{encoded}"},
            },
        ],
    }


@pytest.mark.parametrize(
    "data",
    [
        {},
        [],
        {**plan(), "base_resp": {}},
        {**plan(), "base_resp": {"status_code": 1016, "status_msg": SECRET}},
        plan(model_name="other"),
        plan(current_weekly_status=True),
        plan(current_weekly_status=2),
        plan(current_weekly_used_percent="100%"),
        plan(current_weekly_used_percent=None),
        plan(current_weekly_used_percent="NaN%"),
        plan(current_weekly_total_percent="0%"),
    ],
)
async def test_h3_unverified_or_depleted_never_submits(client, data):
    provider, request = client
    request.return_value = response(data)
    with pytest.raises(h3.H3Error) as error:
        await provider.submit("雨夜", picture(), 4)
    assert SECRET not in str(error.value)
    assert [call.args for call in request.await_args_list] == [("GET", QUOTA)]


@pytest.mark.parametrize("seconds", [3, 4.0, "6", 16, False])
async def test_h3_invalid_inputs_are_local(client, seconds):
    provider, request = client
    with pytest.raises(h3.H3Error):
        await provider.submit("雨夜", picture(), seconds)
    for raw in [b"", b"data", picture(size=(128, 128)), picture(size=(1000, 256))]:
        with pytest.raises(h3.H3Error):
            await provider.submit("雨夜", raw, 4)
    request.assert_not_awaited()


@pytest.mark.parametrize("status", [307, 402, 429, 503, None])
async def test_h3_submission_is_never_repeated_or_echoed(client, status):
    provider, request = client
    prompt = "private-content"
    error = f"{SECRET} {CDN} {prompt}"
    failure = response({"error": error}, status) if status else TimeoutError(error)
    request.side_effect = [response(plan()), failure]
    with pytest.raises(h3.H3Error) as caught:
        await provider.submit(prompt, picture(), 5)
    assert request.await_count == 2
    for sensitive in (SECRET, CDN, "private-content"):
        assert sensitive not in "".join(traceback.format_exception(caught.value))


async def test_h3_streams_without_key_or_redirects(client, monkeypatch, tmp_path):
    provider, request = client
    monkeypatch.setattr(h3, "_POLL_SECONDS", 0)
    request.side_effect = [task("queued"), task("running"), task(), response(video=MP4)]
    target = tmp_path / "clips" / "01.mp4"
    await provider.download("42401", target)
    assert target.read_bytes() == MP4
    assert request.await_count == 4
    for query in request.await_args_list[:-1]:
        assert query.args == ("GET", QUERY)
        assert query.kwargs["headers"]["Authorization"] == f"Bearer {SECRET}"
        assert query.kwargs["allow_redirects"] is False
    media = request.await_args_list[-1]
    assert str(media.args[1]) == CDN
    assert media.kwargs == {"allow_redirects": False}
    assert "Authorization" not in provider._session.headers
    assert isinstance(provider._session.cookie_jar, aiohttp.DummyCookieJar)


@pytest.mark.parametrize(
    "url",
    [
        "http://cdn.hailuoai.com/clip.mp4",
        "https://127.0.0.1/clip.mp4",
        "https://cdn.hailuoai.com.bad.invalid/",
        "https://name@cdn.hailuoai.com/",
        "https://cdn.hailuoai.com:9999/",
        None,
    ],
)
async def test_h3_unsafe_url_rejected(client, url, tmp_path):
    provider, request = client
    request.return_value = task(url=url)
    with pytest.raises(h3.H3Error):
        await provider.download("42401", tmp_path / "01.mp4")
    request.assert_awaited_once()


@pytest.mark.parametrize("status", ["failed", "cancelled", "unexpected"])
async def test_h3_terminal_state_stops_poll(client, tmp_path, status):
    provider, request = client
    request.return_value = task(status)
    with pytest.raises(h3.H3Error):
        await provider.download("42401", tmp_path / "01.mp4")
    request.assert_awaited_once()


@pytest.mark.parametrize(
    "mode", ["redirect", "oversize", "invalid", "timeout", "truncated"]
)
async def test_h3_bad_download_preserves_target(client, tmp_path, mode, monkeypatch):
    provider, request = client
    target = tmp_path / "01.mp4"
    target.write_bytes(b"original")
    media = response(video=MP4)
    if mode == "redirect":
        media.status = 302
    elif mode == "oversize":
        media.content_length = None
        monkeypatch.setattr(h3_media, "_MAX_VIDEO", 100)
    elif mode == "invalid":
        media = response(video=b"<html>sign-in</html>")
    elif mode == "timeout":
        media.content.set_exception(asyncio.TimeoutError(CDN))
    else:
        media.content_length += 1
    request.side_effect = [task(), media]
    with pytest.raises(h3.H3Error) as caught:
        await provider.download("42401", target)
    assert CDN not in "".join(traceback.format_exception(caught.value))
    assert target.read_bytes() == b"original"
    assert list(tmp_path.iterdir()) == [target]
    assert request.await_count == 2


async def test_h3_ordered_references_and_body_limit(client, monkeypatch):
    provider, request = client
    request.side_effect = [response(plan()), response({"task_id": "42"})]
    images = [picture(size=(512 + i, 288)) for i in range(4)]
    await provider.submit("雨夜", images[0], 4, references=images[1:])
    raw = request.await_args.kwargs["data"]
    items = json.loads(raw)["content"][1:]
    assert all(item["role"] == "reference_image" for item in items)
    assert [
        base64.b64decode(item["image_url"]["url"].split(",")[1]) for item in items
    ] == images
    with pytest.raises(h3.H3Error, match="4 张"):
        await provider.submit("雨夜", images[0], 4, references=images)
    monkeypatch.setattr(h3_media, "_MAX_BODY", len(raw) - 1)
    with pytest.raises(h3.H3Error, match="64 MB"):
        await provider.submit("雨夜", images[0], 4, references=images[1:])
    assert request.await_count == 2
