"""[INPUT]: 工作流提供视频参数，宿主环境提供密钥与许可。
[OUTPUT]: BeatMagiBeta 注册表、任务 JSON 和视频地址。
[POS]: ComfyUI 边界先校验输入，再原子消费付费许可。
[PROTOCOL]: 变更时更新此头部，然后检查 AGENTS.md
"""

import json
import os
from threading import Lock

from . import client

_used = set()
_lock = Lock()


def _references(pairs):
    refs = dict(pairs)
    if len(refs) != len(pairs) or refs.keys() - client.REFERENCE_LIMITS.keys():
        raise client.MagiError("Unknown or duplicate reference field")
    return refs


def _authorize(permit):
    key = os.getenv("BEATAPI_API_KEY")
    client.validate_key(key)
    client.validate_permit(permit)
    with _lock:
        if permit != os.getenv("BEATAPI_BETA_REQUEST_ID") or permit in _used:
            raise client.MagiError("A matching unused host permit is required")
        # 提交结果不明时也不能恢复许可。
        _used.add(permit)
    return key


class BeatMagiBeta:
    @classmethod
    def INPUT_TYPES(cls):
        return {
            "required": {
                "prompt": (
                    "STRING",
                    {
                        "multiline": True,
                        "default": "Track a paper boat under a stone bridge. Rain taps the water.",
                    },
                ),
                "duration": ("INT", {"default": 5, "min": 4, "max": 30}),
                "aspect_ratio": (list(client.ASPECT_RATIOS),),
                "approve_beta_paid": ("BOOLEAN", {"default": False}),
                "beta_request_id": ("STRING", {"default": ""}),
            },
            "optional": {
                "references_json": ("STRING", {"multiline": True, "default": "{}"}),
            },
        }

    RETURN_TYPES = ("STRING", "STRING")
    RETURN_NAMES = ("result_json", "video_url")
    FUNCTION = "run"
    CATEGORY = "BeatAPI/video"
    OUTPUT_NODE = True

    def run(
        self,
        prompt,
        duration=5,
        aspect_ratio="16:9",
        approve_beta_paid=False,
        beta_request_id="",
        references_json="{}",
    ):
        try:
            refs = json.loads(references_json, object_pairs_hook=_references)
        except (TypeError, ValueError, RecursionError):
            raise client.MagiError("Invalid references JSON") from None
        if not isinstance(refs, dict):
            raise client.MagiError("References must be a JSON object")

        result = client.plan(prompt, duration, aspect_ratio=aspect_ratio, **refs)
        url = ""
        if approve_beta_paid is True:
            result = client.generate(
                prompt,
                duration,
                aspect_ratio=aspect_ratio,
                **refs,
                api_key=_authorize(beta_request_id),
                request_id=beta_request_id,
                confirm_beta_paid=True,
            )
            url = result["task"]["urls"][0]
        text = json.dumps(result, ensure_ascii=False)
        return {"ui": {"text": [text]}, "result": (text, url)}


NODE_CLASS_MAPPINGS = {"BeatMagiBeta": BeatMagiBeta}
NODE_DISPLAY_NAME_MAPPINGS = {"BeatMagiBeta": "MAGI-2.5 Video"}
