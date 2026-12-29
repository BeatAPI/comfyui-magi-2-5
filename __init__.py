"""MAGI-2.5 migration report node. No model download or credentials in graphs."""

import os
import json
from .client import compare


class BeatMagiMigration:
    @classmethod
    def INPUT_TYPES(cls):
        return {
            "required": {
                "prompt": (
                    "STRING",
                    {
                        "multiline": True,
                        "default": "Paper boat under a stone bridge, rain falling.",
                    },
                ),
                "baseline_seconds": ("INT", {"default": 8, "min": 4, "max": 30}),
                "approve_paid_baseline": ("BOOLEAN", {"default": False}),
                "request_id": ("STRING", {"default": ""}),
            }
        }

    RETURN_TYPES = ("STRING",)
    RETURN_NAMES = ("migration_report",)
    FUNCTION = "compare_migration"
    CATEGORY = "BeatAPI/video"
    OUTPUT_NODE = True

    def compare_migration(
        self, prompt, baseline_seconds, approve_paid_baseline=False, request_id=""
    ):
        if approve_paid_baseline is True and (
            not request_id or request_id != os.getenv("BEATAPI_REQUEST_ID")
        ):
            raise ValueError(
                "A paid comparison baseline requires a matching host request ID"
            )
        result = compare(
            prompt,
            baseline_seconds,
            api_key=os.getenv("BEATAPI_API_KEY"),
            request_id=request_id,
            confirm_paid=approve_paid_baseline,
        )
        text = json.dumps(result, ensure_ascii=False)
        summary = (
            text
            if result["dryRun"]
            else "MAGI-2.5 coming soon. MAGI-2 baseline recorded."
        )
        return {"ui": {"text": [summary]}, "result": (text,)}


NODE_CLASS_MAPPINGS = {"BeatMagiMigration": BeatMagiMigration}
NODE_DISPLAY_NAME_MAPPINGS = {"BeatMagiMigration": "BeatAPI MAGI-2.5 Migration"}
