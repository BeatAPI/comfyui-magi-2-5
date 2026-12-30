"""[INPUT]: 节点、示例图、模拟 HTTPS 和本地套接字对。
[OUTPUT]: 离线验证请求、单次许可、错误脱敏与超时。
[POS]: 覆盖工作流到客户端的付费边界。
[PROTOCOL]: 变更时更新此头部，然后检查 AGENTS.md
"""

import socket, threading, time
from types import SimpleNamespace
import sys, importlib.util, os
from pathlib import Path

root = Path(__file__).resolve().parents[1]
spec = importlib.util.spec_from_file_location("beat_node", root / "__init__.py")
mod = importlib.util.module_from_spec(spec)
sys.modules[spec.name] = mod
spec.loader.exec_module(mod)
c = mod.client
import unittest, json
from unittest.mock import patch, MagicMock


def task(state, **kwargs):
    return dict(
        data=dict(
            id="task_demo",
            task_kind="video",
            capability_id=c.MODEL,
            status=state,
            **kwargs,
        )
    )


def response(status, body):
    r = MagicMock(status=status)
    r.read.return_value = json.dumps(body).encode()
    return r


opts = dict(
    confirm_beta_paid=True, api_key="offline-marker", request_id="test-request-id-123"
)
done = task("succeeded", output={"url": "https://media.beatapi.io/demo.mp4"})


class ClientTests(unittest.TestCase):
    def setUp(self):
        self.net = patch.object(c.http.client, "HTTPSConnection")
        self.conn = self.net.start().return_value
        self.addCleanup(self.net.stop)

    def test_plan(self):
        self.assertEqual(c.MODEL, "magi-2.5-beta")
        self.assertEqual(
            c.plan("boat"),
            {
                "dryRun": True,
                "request": dict(
                    model=c.MODEL,
                    prompt="boat",
                    duration=5,
                    aspect_ratio="16:9",
                    resolution="1080p",
                    generate_audio=True,
                ),
            },
        )
        for field, limit in c.REFERENCE_LIMITS.items():
            urls = ["https://media.example.com/a"] * limit
            req = c.plan("x" * 15000, 30, aspect_ratio="21:9", **{field: urls})
            urls.append(urls[0])
            self.assertEqual(len(req["request"][field]), limit)
            for invalid in ([], urls, "https://example.com"):
                with self.assertRaises(c.MagiError):
                    c.plan("x", **{field: invalid})
        self.conn.request.assert_not_called()

    def test_invalid_settings(self):
        for kwargs in (
            dict(aspect_ratio="2:1"),
            dict(resolution="720p"),
            dict(generate_audio=False),
            dict(generate_audio=1),
            dict(frame="a"),
        ):
            with self.assertRaises(c.MagiError):
                c.plan("boat", **kwargs)
        for url in (
            "http://example.org",
            "https://a:b@example.org",
            "https://@example.org",
            "https://example.org:99999",
            "https://example.org/\x00",
            "https://example.org/\n",
            "https://127.0.0.1",
            "https://10.0.0.1",
            "https://[::1]",
            "https://localhost",
            "https://127.1",
            "https://bad..org",
        ):
            with self.assertRaises(c.MagiError):
                c.plan("boat", reference_videos=[url])
        self.conn.request.assert_not_called()

    def test_preview(self):
        for flag in [1, None, False, "true"]:
            self.assertTrue(c.generate("boat", confirm_beta_paid=flag)["dryRun"])
        for text, d in [
            ("\ud800", 4),
            ("x" * 15001, 4),
            (" ", 8),
            ("x", 3),
            ("x", 31),
            ("x", 4.5),
        ]:
            with self.assertRaises(c.MagiError):
                c.plan(text, d)
        with self.assertRaises(c.MagiError):
            c.poll("../bad", api_key="offline")
        with self.assertRaises(c.MagiError):
            c.generate("boat", confirm_beta_paid=True)
        self.conn.request.assert_not_called()

    @patch.object(c.time, "sleep")
    def test_paid_mock(self, sleep):
        self.conn.getresponse.side_effect = [
            response(201, task("queued", poll_after_seconds=3)),
            response(200, done),
        ]
        self.assertEqual(
            c.generate("boat", **opts)["task"]["url"],
            done["data"]["output"]["url"],
        )
        sleep.assert_called_once_with(3)
        send, get = self.conn.request.call_args_list
        self.assertEqual(send.args[:2], ("POST", "/v1/videos/tasks"))
        self.assertEqual(json.loads(send.args[2]), c.plan("boat")["request"])
        self.assertEqual(send.args[3]["Idempotency-Key"], opts["request_id"])
        self.assertEqual(get.args, ("GET", "/v1/tasks/task_demo"))

    @patch.object(c.time, "sleep")
    def test_cutoff(self, sleep):
        self.conn.getresponse.return_value = response(200, task("processing"))
        with self.assertRaisesRegex(c.MagiError, "limit"):
            c.poll("task_demo", api_key="offline")
        self.assertEqual(self.conn.request.call_count, 60)

    def test_stop(self):
        for t in [
            None,
            {},
            task("failed", error_message=opts["api_key"]),
            task("editing"),
            task("succeeded"),
            task("succeeded", output={"url": "http://bad"}),
            task("queued", poll_after_seconds=-1),
        ]:
            self.conn.getresponse.return_value = response(200, t)
            with self.assertRaises(c.MagiError) as e:
                c.poll("task_demo", api_key="offline")
            self.assertNotIn(opts["api_key"], str(e.exception))
        for code in [302, 401, 402, 409, 429, 503]:
            self.conn.getresponse.return_value = response(code, {})
            with self.assertRaisesRegex(c.MagiError, str(code)):
                c.generate("boat", **opts)
        self.conn.getresponse.side_effect = OSError(opts["api_key"])
        with self.assertRaisesRegex(c.MagiError, "Transport") as error:
            c.generate("boat", **opts)

        self.assertNotIn(opts["api_key"], str(error.exception))

    def test_graph(self):
        node = json.loads((root / "examples/prompt.json").read_text())["1"]
        self.assertEqual(node["class_type"], "BeatMagiBeta")
        instance = mod.NODE_CLASS_MAPPINGS[node["class_type"]]()
        schema = instance.INPUT_TYPES()
        inputs = node["inputs"]
        self.assertEqual(
            inputs.keys(), schema["required"].keys() | schema["optional"].keys()
        )
        self.assertIs(inputs["approve_beta_paid"], False)
        self.assertEqual(inputs["beta_request_id"], "")
        text, url = getattr(instance, instance.FUNCTION)(**inputs)["result"]
        self.assertEqual(json.loads(text), c.plan(inputs["prompt"]))
        self.assertEqual(url, "")
        self.conn.request.assert_not_called()

    def test_references(self):
        run = mod.BeatMagiBeta().run
        for raw in (
            "{",
            "null",
            "[]",
            '{"api_key":"secret"}',
            '{"confirm_beta_paid":true}',
            '{"reference_images":[]}',
            '{"reference_images":[],"reference_images":["https://example.org"]}',
        ):
            with self.assertRaises(c.MagiError):
                run("boat", references_json=raw)
        refs = {"reference_images": ["https://example.com/boat.png"]}
        result = run("boat", references_json=json.dumps(refs))["result"]
        self.assertEqual(json.loads(result[0]), c.plan("boat", **refs))
        self.conn.request.assert_not_called()

    def test_host_permit(self):
        run = mod.BeatMagiBeta().run
        permit = opts["request_id"]
        with patch.dict(os.environ, {}, clear=True):
            for key, host, graph in [
                ("", permit, permit),
                (" ", permit, permit),
                ("key", "", ""),
                ("key", "other", permit),
                ("key", "bad", "bad"),
            ]:
                os.environ.update(BEATAPI_API_KEY=key, BEATAPI_BETA_REQUEST_ID=host)
                with self.assertRaises(c.MagiError):
                    run("boat", approve_beta_paid=True, beta_request_id=graph)
            self.conn.request.assert_not_called()

    def test_permit_consumed_even_on_conflict(self):
        for status in (201, 409):
            permit = f"offline-permit-{status}"
            env = dict(BEATAPI_API_KEY=opts["api_key"], BEATAPI_BETA_REQUEST_ID=permit)
            kwargs = dict(approve_beta_paid=True, beta_request_id=permit)
            with patch.dict(os.environ, env):
                self.conn.reset_mock()
                self.conn.getresponse.return_value = response(status, done)
                with self.assertRaises(c.MagiError):
                    mod.BeatMagiBeta().run("", **kwargs)
                if status == 201:
                    text, url = mod.BeatMagiBeta().run("boat", **kwargs)["result"]
                    self.assertEqual(url, json.loads(text)["task"]["urls"][0])
                    self.assertNotIn(opts["api_key"], text)
                else:
                    with self.assertRaisesRegex(c.MagiError, "409"):
                        mod.BeatMagiBeta().run("boat", **kwargs)
                with self.assertRaisesRegex(c.MagiError, "unused"):
                    mod.BeatMagiBeta().run("boat", **kwargs)
                self.conn.request.assert_called_once()


class DeadlineTests(unittest.TestCase):
    """Use the real HTTP parser on a private socket pair, without DNS or TLS."""

    def check_interrupted(self, mode):
        client, peer = socket.socketpair()
        self.addCleanup(client.close)
        self.addCleanup(peer.close)
        send_log = []
        stopped = threading.Event()
        clock = SimpleNamespace(monotonic=lambda: time.monotonic() + clock.jump, jump=0)
        clock.sleep = lambda seconds: setattr(clock, "jump", seconds + 0.75)

        def connect(conn):
            conn.sock = client
            client.settimeout(conn.timeout)

        def stream():
            try:
                peer.settimeout(2)
                send_log.append(peer.recv(8192).split(b" ", 1)[0])
                data = json.dumps(done).encode()
                headers = (
                    b"HTTP/1.1 200 OK\r\nConnection: close\r\nContent-Length: "
                    + str(len(data)).encode()
                    + b"\r\n\r\n"
                )
                if mode == "silent":
                    peer.recv(1)
                elif mode == "headers":
                    for byte in headers:
                        time.sleep(0.03)
                        peer.sendall(bytes([byte]))
                else:
                    peer.sendall(headers)
                    for i in range(0, len(data), 6):
                        time.sleep(0.04)
                        peer.sendall(data[i : i + 6])
            except (BrokenPipeError, ConnectionResetError):
                pass
            finally:
                stopped.set()

        thread = threading.Thread(target=stream, daemon=True)
        thread.start()
        start = time.monotonic()
        with (
            patch.object(c, "time", clock),
            patch.object(c.http.client.HTTPSConnection, "connect", connect),
        ):
            with self.assertRaisesRegex(c.MagiError, "task_demo.*limit"):
                c.poll("task_demo", api_key="offline", initial_delay=599)
        elapsed = time.monotonic() - start
        self.assertLess(elapsed, 0.8)
        self.assertTrue(
            stopped.wait(0.3), "caller returned without interrupting the socket"
        )
        thread.join(0.5)
        self.assertEqual(send_log, [b"GET"])

    def test_trickled_body(self):
        self.check_interrupted("body")

    def test_trickled_headers(self):
        self.check_interrupted("headers")

    def test_no_response(self):
        self.check_interrupted("silent")

    def test_exact_boundary_rejects_late_success(self):
        clock = MagicMock()
        clock.monotonic.return_value = 0

        def finish():
            clock.monotonic.return_value = 600
            return done["data"]

        with (
            patch.object(c, "time", clock),
            patch.object(c.http.client, "HTTPSConnection") as net,
        ):
            with self.assertRaisesRegex(c.MagiError, "task_demo.*limit"):
                c.poll("task_demo", api_key="offline", initial_delay=600)
            net.assert_not_called()
            clock.sleep.side_effect = lambda seconds: setattr(
                clock.monotonic, "return_value", seconds
            )
            net.return_value.getresponse.return_value = response(200, done)
            with patch.object(c, "_parse", side_effect=lambda *_: finish()):
                with self.assertRaisesRegex(c.MagiError, "task_demo.*limit"):
                    c.poll("task_demo", api_key="offline", initial_delay=599)
            net.return_value.request.assert_called_once()

    def test_late_connect_cannot_submit_paid_task(self):
        release, closed = threading.Event(), threading.Event()
        with (
            patch.object(c, "_REQUEST_SECONDS", 0.15),
            patch.object(c.http.client, "HTTPSConnection") as net,
        ):
            net.return_value.connect.side_effect = lambda: release.wait(2)
            net.return_value.close.side_effect = closed.set
            start = time.monotonic()
            try:
                with self.assertRaisesRegex(c.MagiError, "Request time limit"):
                    c.generate("boat", **opts)
                self.assertLess(time.monotonic() - start, 0.8)
            finally:
                release.set()
            self.assertTrue(closed.wait(1))
            net.return_value.request.assert_not_called()
