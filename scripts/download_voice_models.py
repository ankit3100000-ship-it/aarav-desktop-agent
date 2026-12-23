"""Download the speech models once (~2.2 GB). AARAV then uses them offline.

Usage: uv run python scripts/download_voice_models.py
"""

import os

os.environ["HF_HUB_DISABLE_TELEMETRY"] = "1"

from huggingface_hub import hf_hub_download, snapshot_download  # noqa: E402

from aarav.core.config import load_settings  # noqa: E402

WHISPER = ("Systran/faster-whisper-small", "536b0662742c02347bc0e980a01041f333bce120")
# Hears Hindi much better. Used on the graphics card; the small one is for the processor.
LARGE = ("deepdml/faster-whisper-large-v3-turbo-ct2", "4df90f75321148c3a29a9e2351b7ddf8f5b115a8")
VOICE = "hi/hi_IN/pratham/medium/hi_IN-pratham-medium.onnx"


def main() -> None:
    models = load_settings().data_dir / "models"
    snapshot_download(WHISPER[0], revision=WHISPER[1], local_dir=models / "whisper-small")
    snapshot_download(LARGE[0], revision=LARGE[1], local_dir=models / "whisper-turbo")
    for name in (VOICE, f"{VOICE}.json", VOICE.rsplit("/", 1)[0] + "/MODEL_CARD"):
        hf_hub_download("rhasspy/piper-voices", name, local_dir=models / "piper")
    print(f"Voice models are ready in {models}")


if __name__ == "__main__":
    main()
