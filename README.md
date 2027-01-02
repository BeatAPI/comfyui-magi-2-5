# MAGI-2.5 ComfyUI Custom Node

MAGI-2.5 is Sand.ai's 1080p synced-audio video generation model (released December 28, 2026) for 4–30 second clips, `@video1` remakes, and shot extensions.
The ComfyUI custom node provides a local request preview and a video URL after approved generation for the [MAGI-2.5 API](https://beatapi.io/magi-2-5-api), following the [MAGI-2.5 API documentation](https://beatapi.io/docs/api-reference/video-api/magi-2-5).

[MAGI-2.5 video examples and prompts](https://beatapi.io/magi-2-5-prompts) · [API pricing](https://beatapi.io/pricing) · [Video walkthrough](#video-walkthrough)

![MAGI-2.5 ComfyUI Custom Node](cover.png)

## MAGI-2.5 API specs

| Setting | Value |
| --- | --- |
| Model ID | `magi-2.5-beta` |
| Duration | 4–30 whole seconds (default 5) |
| Resolution | 1080p |
| Aspect ratios | 16:9 (default), 9:16, 1:1, 4:3, 3:4, 21:9 |
| Synced audio | Always on, included at no extra cost |
| Multimodal references | Up to 10 images, 5 videos and 5 audio clips at no extra cost |
| Pricing | $1.20 per clip for any supported duration (December 2026) |
| Failed-job refund | Automatic 100% refund for failed or moderation-blocked jobs |

The `magi-2.5-beta` model accepts 1–15,000 prompt characters. Setting `generate_audio: false` returns HTTP 400. Use the [MAGI-2 API](https://beatapi.io/magi-2-api) for silent clips or fixed start and end frames.

## Video walkthrough

[![MAGI-2.5 API Beta | $1.20 per 1080p Video with Sound, Pricing & Python Guide](https://i.ytimg.com/vi/uOxIEkwsLIw/maxresdefault.jpg)](https://www.youtube.com/watch?v=uOxIEkwsLIw)

Watch the 3m25s English walkthrough on YouTube: [MAGI-2.5 API Beta | $1.20 per 1080p Video with Sound, Pricing & Python Guide](https://www.youtube.com/watch?v=uOxIEkwsLIw)

- `00:00` MAGI-2.5 API Live Overview
- `00:35` MAGI-2.5 vs MAGI-2 (482B Open Weights)
- `01:20` Real Pricing & Multi-Model Routing Math
- `02:10` MAGI-2.5 Beta API Request & Limits
- `02:50` Quick Start & Migration Links

Russian version (3m24s): [MAGI-2.5 API Beta | 120 ₽/видео в 1080p со звуком, цены и пример на Python](https://www.youtube.com/watch?v=UN4KIm1tjnQ)

## Install in ComfyUI

Clone version 0.2.0 into `ComfyUI/custom_nodes/comfyui-magi-2-5`. The node uses Python 3.10+ and the standard library only. Restart ComfyUI and select **BeatAPI/video → MAGI-2.5 Video**.

## Preview a workflow offline

Use [examples/prompt.json](examples/prompt.json) as the API prompt object, not a canvas export. In the editor, add `BeatMagiBeta`, set the prompt, duration and aspect ratio, leave `approve_beta_paid: false` and keep `beta_request_id` empty. Queue once without credentials.

The `result_json` output contains `dryRun: true` and `request.model: "magi-2.5-beta"`. The `video_url` output stays empty until a paid task succeeds.

## Set `references_json`

Use `{}` for text alone. For a remake, try “Keep the camera movement from @video1, match the lighting in @image1 and time the cut to @audio1.” Replace the sample URLs with public HTTPS files you have permission to use.

```json
{
  "reference_images": ["https://media.example.com/light.webp"],
  "reference_videos": ["https://media.example.com/motion.mp4"],
  "reference_audios": ["https://media.example.com/cue.wav"]
}
```

Reference numbers start at 1 within each array. Each video or audio file must last 2–30 seconds, with separate 30-second totals for video and audio. Offline planning cannot verify file access or runtime.

## Approve one paid clip

1. Review the draft and current [API pricing](https://beatapi.io/pricing) with the payer. Use a trusted, private ComfyUI host.
2. After explicit approval, supply `BEATAPI_API_KEY` and a fresh UUID in `BEATAPI_BETA_REQUEST_ID` through the host environment. Never put the API key in a graph.
3. Set `beta_request_id` to the matching UUID, enable `approve_beta_paid` and queue once. The host consumes the permit before submitting, even if delivery fails. The process-local lock does not span workers or restarts. Remove the permit before restarting and clear approval and the ID before exporting.
4. Read `task.urls[0]` from `result_json` or use `video_url` directly. Recover a known task with `client.poll(task_id, api_key=key, initial_delay=8)`, not another paid queue.

After HTTP 409, timeout or uncertain delivery, check task history. Never resubmit automatically. A local timeout does not cancel a remote task. Polling uses `GET /v1/tasks/{task_id}` with an eight-second default interval for pending jobs, at most 60 reads in ten minutes and a 20-second request limit.

Keep keys, prompts, IDs and media links private. Generated URLs last at least 72 hours. Save the MP4 to your own storage.

## Upgrade from 0.1.0 to 0.2.0

Remove `BeatMagiMigration` from old graphs. Add `BeatMagiBeta` and reconnect the two string outputs instead of `migration_report`. Preview the new request before approving a clip.

## Companion MAGI-2.5 repositories

| Repository | Use |
| --- | --- |
| [magi-2-5-api](https://github.com/BeatAPI/magi-2-5-api) | Python and TypeScript SDK |
| [magi-2-5-mcp](https://github.com/BeatAPI/magi-2-5-mcp) | MCP tools over stdio |
| [n8n-nodes-magi-2-5](https://github.com/BeatAPI/n8n-nodes-magi-2-5) | Manual n8n workflow |
| [comfyui-magi-2-5](https://github.com/BeatAPI/comfyui-magi-2-5) | ComfyUI workflow node |
| [awesome-magi-2-5-prompts](https://github.com/BeatAPI/awesome-magi-2-5-prompts) | 1080p examples and bilingual prompts |
| [open-weight video API economics benchmark](https://github.com/BeatAPI/open-weight-video-api-economics-benchmark) | Self-hosting cost comparisons |
