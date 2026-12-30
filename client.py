"""[INPUT]: 标准库校验视频参数并发送 HTTPS 请求。
[OUTPUT]: plan 离线预览，generate 单次提交，poll 只读查询。
[POS]: 节点与视频任务接口之间的无依赖客户端。
[PROTOCOL]: 变更时更新此头部，然后检查 AGENTS.md
"""

import http.client
import ipaddress
import json
import re
import socket
import time
from concurrent.futures import Future, TimeoutError as FutureTimeout
from contextlib import suppress
from threading import Thread
from urllib.parse import urlsplit

MODEL = "magi-2.5-beta"
API_HOST = "api.beatapi.io"
ASPECT_RATIOS = ("16:9", "9:16", "1:1", "4:3", "3:4", "21:9")


class MagiError(RuntimeError):
    """Public, sanitized diagnostic."""


REFERENCE_LIMITS = {
    "reference_images": 10,
    "reference_videos": 5,
    "reference_audios": 5,
}


def _public_host(host):
    if not host or "%" in host:
        return False
    try:
        address = ipaddress.ip_address(host)
    except ValueError:
        name = host.removesuffix(".").encode("idna").decode("ascii").lower()
        labels = name.split(".")
        return (
            len(name) <= 253
            and len(labels) > 1
            and labels[-1] not in {"local", "localhost", "internal", "lan"}
            and re.fullmatch(r"[a-z][a-z0-9-]*", labels[-1])
            and all(
                re.fullmatch(r"[a-z0-9](?:[a-z0-9-]{0,61}[a-z0-9])?", x) for x in labels
            )
        )
    return address.is_global and not address.is_multicast


def _https(url):
    if (
        not isinstance(url, str)
        or not re.fullmatch(r"https://[^\s\\/?#@]+(?:[/?#][^\s\\]*)?", url)
        or re.search(r"[\x00-\x1f\x7f-\x9f\ud800-\udfff]", url)
    ):
        return False
    try:
        parts = urlsplit(url)
        return bool(
            _public_host(parts.hostname)
            and not parts.netloc.endswith(":")
            and not parts.username
            and not parts.password
            and parts.port != 0
        )
    except ValueError:
        return False


def plan(
    prompt: str,
    duration: int = 5,
    *,
    aspect_ratio="16:9",
    resolution="1080p",
    generate_audio=True,
    **refs,
) -> dict:
    if (
        not isinstance(prompt, str)
        or not prompt.strip()
        or len(prompt) > 15000
        or re.search(r"[\ud800-\udfff]", prompt)
    ):
        raise MagiError("Enter 1 to 15000 valid characters")
    if type(duration) is not int or not 4 <= duration <= 30:
        raise MagiError("Use 4 to 30 whole seconds")
    if (
        aspect_ratio not in ASPECT_RATIOS
        or resolution != "1080p"
        or generate_audio is not True
    ):
        raise MagiError("Invalid MAGI-2.5 video settings")
    payload = dict(
        model=MODEL,
        prompt=prompt,
        duration=duration,
        aspect_ratio=aspect_ratio,
        resolution=resolution,
        generate_audio=True,
    )
    if refs.keys() - REFERENCE_LIMITS.keys():
        raise MagiError("Unsupported MAGI-2.5 parameters")
    for field, limit in REFERENCE_LIMITS.items():
        if field not in refs:
            continue
        items = refs[field]
        if (
            type(items) is not list
            or not 1 <= len(items) <= limit
            or not all(_https(x) for x in items)
        ):
            raise MagiError(f"Invalid {field}")
        payload[field] = items.copy()
    return dict(dryRun=True, request=payload)


def _valid_id(value):
    return isinstance(value, str) and re.fullmatch(r"task_[A-Za-z0-9_-]{1,128}", value)


def _parse(body, expected):
    t = body.get("data") if isinstance(body, dict) else None
    if (
        not isinstance(t, dict)
        or not _valid_id(t.get("id"))
        or (expected and expected != t["id"])
        or t.get("task_kind") != "video"
        or t.get("capability_id") != MODEL
        or t.get("model", MODEL) != MODEL
    ):
        raise MagiError("Unexpected task identity")
    state = t.get("status")
    if state == "failed":
        raise MagiError("Task failed")
    if state == "succeeded":
        out = t.get("output")
        if isinstance(out, dict):
            media = out.get("media")
            urls = (
                [out.get("url")]
                if "media" not in out
                else [
                    m.get("url")
                    for m in media
                    if isinstance(m, dict) and m.get("type") == "video"
                ]
                if isinstance(media, list)
                else []
            )
            if urls and all(_https(u) for u in urls):
                return dict(id=t["id"], status=state, url=urls[0], urls=urls)
        raise MagiError("Missing secure video URL")
    if state not in ("queued", "processing"):
        raise MagiError("Unexpected video status")
    delay = t.get("poll_after_seconds", 8)
    if type(delay) is not int or not 1 <= delay <= 600:
        raise MagiError("Invalid polling interval")
    return dict(id=t["id"], status=state, delay=delay)


_REQUEST_SECONDS = 20


def validate_key(key):
    if not isinstance(key, str) or not re.fullmatch(r"[!-~]+", key):
        raise MagiError("Set a BeatAPI credential")


def _request(key, task_id=None, payload=None, nonce=None, *, deadline=None):
    validate_key(key)
    end = time.monotonic() + _REQUEST_SECONDS
    if deadline is not None:
        end = min(end, deadline)
    timeout_message = (
        "Polling limit reached"
        if end == deadline
        else "Request time limit reached. Check task history before retrying"
    )

    def remaining():
        seconds = end - time.monotonic()
        if seconds <= 0:
            raise TimeoutError
        return seconds

    # Idle socket timeouts alone allow a trickle of bytes to run indefinitely.
    # Bound the caller's wait even during DNS/TLS. A late connect must not send.
    result = Future()
    sock = None

    def exchange():
        nonlocal sock
        conn = http.client.HTTPSConnection(API_HOST, timeout=remaining())
        headers = {"Authorization": "Bearer " + key}
        try:
            conn.connect()
            # Keep the handle even if a Connection: close response detaches it.
            sock = conn.sock
            remaining()
            if task_id:
                conn.request("GET", "/v1/tasks/" + task_id, headers=headers)
            else:
                headers.update(
                    {"Content-Type": "application/json", "Idempotency-Key": nonce}
                )
                body = json.dumps(
                    payload, ensure_ascii=False, separators=(",", ":")
                ).encode()
                remaining()
                conn.request("POST", "/v1/videos/tasks", body, headers)
            remaining()
            response = conn.getresponse()
            try:
                remaining()
                if response.status != (200 if task_id else 201):
                    raise MagiError(
                        f"BeatAPI HTTP {response.status}. Check task history before retrying"
                    )
                raw = response.read(1048577)
                remaining()
                return _parse(json.loads(raw), task_id)
            finally:
                response.close()
        finally:
            conn.close()

    def worker():
        try:
            result.set_result(exchange())
        except Exception as exc:
            result.set_exception(exc)

    Thread(target=worker, daemon=True).start()
    try:
        task = result.result(timeout=remaining())
        remaining()
        return task
    except (TimeoutError, FutureTimeout):
        # Interrupt an in-flight header/body read. The worker owns final close.
        if sock is not None:
            with suppress(OSError):
                sock.shutdown(socket.SHUT_RDWR)
        raise MagiError(timeout_message) from None
    except MagiError:
        raise
    except Exception:
        raise MagiError(
            "Transport or response error. Check task history before retrying"
        ) from None


def poll(task_id: str, *, api_key: str, initial_delay: int = 0) -> dict:
    """Read a MAGI-2.5 task with GET only."""
    return dict(dryRun=False, task=_wait(task_id, api_key, initial_delay))


def _wait(task_id, api_key, initial_delay):
    if not _valid_id(task_id):
        raise MagiError("Invalid task ID")
    if type(initial_delay) is not int or not 0 <= initial_delay <= 600:
        raise MagiError("Invalid delay")
    delay = initial_delay
    deadline = time.monotonic() + 600
    try:
        for _ in range(60):
            if time.monotonic() + delay >= deadline:
                break
            if delay:
                time.sleep(delay)
            if time.monotonic() >= deadline:
                break
            t = _request(api_key, task_id, deadline=deadline)
            if time.monotonic() >= deadline:
                break
            if t["status"] == "succeeded":
                return t
            delay = t["delay"]
        raise MagiError("Polling limit reached")
    except MagiError as err:
        raise MagiError(f"{task_id}: {err}") from None


def validate_permit(request_id):
    if not isinstance(request_id, str) or not re.fullmatch(
        r"[A-Za-z0-9_-]{16,80}", request_id
    ):
        raise MagiError(
            "Provide a unique request ID (16 to 80 letters, digits, - or _)"
        )


def generate(
    prompt: str,
    duration: int = 5,
    *,
    api_key=None,
    request_id=None,
    confirm_beta_paid=False,
    wait=True,
    **inputs,
) -> dict:
    """Only explicit MAGI-2.5 approval sends a request."""
    draft = plan(prompt, duration, **inputs)
    if confirm_beta_paid is not True:
        return draft
    payload = draft["request"]
    validate_permit(request_id)
    t = _request(api_key, payload=payload, nonce=request_id)
    if t["status"] != "succeeded" and wait is not False:
        t = _wait(t["id"], api_key, t["delay"])
    return dict(dryRun=False, task=t)
