"""Download the speech models once (~550 MB). AARAV then uses them offline.

Usage: uv run python scripts/download_voice_models.py
"""

import os

os.environ["HF_HUB_DISABLE_TELEMETRY"] = "1"

from huggingface_hub import hf_hub_download, snapshot_download  # noqa: E402

from aarav.core.config import load_settings  # noqa: E402

WHISPER = ("Systran/faster-whisper-small", "536b0662742c02347bc0e980a01041f333bce120")
VOICE = "hi/hi_IN/pratham/medium/hi_IN-pratham-medium.onnx"


def main() -> None:
    models = load_settings().data_dir / "models"
    snapshot_download(WHISPER[0], revision=WHISPER[1], local_dir=models / "whisper-small")
    for name in (VOICE, f"{VOICE}.json", VOICE.rsplit("/", 1)[0] + "/MODEL_CARD"):
        hf_hub_download("rhasspy/piper-voices", name, local_dir=models / "piper")
    print(f"Voice models are ready in {models}")


if __name__ == "__main__":
    main()
