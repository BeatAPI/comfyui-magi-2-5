# MAGI-2.5 API preview | ComfyUI custom node

[MAGI-2.5 API](https://beatapi.io/magi-2-5-api) is coming soon on BeatAPI. Review migration blockers inside your graph without downloading model weights. The default comparison runs locally. Only the MAGI-2 side of the MAGI-2.5 vs MAGI-2 migration report can submit a paid task.

![MAGI-2.5 migration checklist for ComfyUI custom node](cover.png)

## Build a migration report in ComfyUI

Copy this checkout to `ComfyUI/custom_nodes/comfyui-magi-2-5`. Check that `__init__.py` sits directly inside the directory. Restart ComfyUI. The node uses Python 3.10+ and the standard library.

Add **BeatAPI MAGI-2.5 Migration** from **BeatAPI → video**. Leave `approve_paid_baseline` off, connect `migration_report` to a text display and queue one graph. Both sides appear in the same JSON string. The `baseline_seconds` setting applies only to the reference side. `examples/prompt.json` uses the ComfyUI queue API format, separate from the visual editor format.

To add a paid reference to the report, start a trusted local host with BEATAPI_API_KEY and a fresh UUID in BEATAPI_REQUEST_ID. Enter that UUID in `request_id`, enable approval and queue one item. Approval persists until cleared. Disable it, clear the UUID, remove the host permit and restart before sharing or reusing the graph. A paid result includes a private URL in the JSON output.

## Read the migration report

Use the same shot brief to decide what you can carry forward. For a paper boat passing under an arch, record whether it stays in frame and whether the rain sound matches the scene. Keep those observations with your brief for a future comparison. No MAGI-2.5 output has been measured here.

| Check on 2026-12-29 | MAGI-2.5 target | MAGI-2 baseline |
| --- | --- | --- |
| Availability on BeatAPI | Coming soon | Available for the comparison |
| Request | Wait for a published model ID and input schema | This planner uses text, 4–30 whole seconds, 16:9, 1080p and synchronized audio |
| Price | Unpublished | $0.64 for eight seconds at the listed rate |
| Result | No submission, task or video | Optional paid task with a private URL on success |

The offline report puts release status and the checks still needed in `target`. Only `baseline.request` contains a request body. For a paid comparison, `baseline.task` contains the task state instead. Never assume the target will accept the same fields. Recheck the official contract and pricing before using either side.

## Avoid duplicate charges

A paid comparison submits one baseline request. Use a fresh UUID for each separately approved job. Within 24 hours, the same idempotency key and byte-identical request can replay a successful response. On an interrupted submission or HTTP 409, check task history before doing anything else. On HTTP 401 check the credential, on 402 check the balance, and on 429 wait before checking again.

Polling follows the server delay, with an eight-second fallback, up to 60 reads or ten minutes. Each request has a 20-second limit. Failure or an unexpected response stops the client. A local timeout does not cancel a submitted job. Protect the brief, task ID, key and output URL. The client never downloads the video.
