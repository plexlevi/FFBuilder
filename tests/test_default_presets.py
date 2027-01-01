import json
import re
from pathlib import Path

DEFAULT_DIR = (
    Path(__file__).resolve().parents[1]
    / "app"
    / "templates"
    / "default_templates"
)


def _load_all():
    out = {}
    for path in sorted(DEFAULT_DIR.rglob("*.json")):
        rel = path.relative_to(DEFAULT_DIR).as_posix()
        out[rel] = json.loads(path.read_text(encoding="utf-8"))
    return out


def test_default_presets_are_valid_and_cover_categories():
    templates = _load_all()
    categories = {rel.split("/", 1)[0] for rel in templates}
    expected = {
        "Basic Video",
        "Basic Audio",
        "Images",
        "Professional",
        "Video sound",
        "DAW",
    }
    assert expected.issubset(categories)

    for rel, data in templates.items():
        assert isinstance(data, dict), rel
        assert str(data.get("name", "")).strip(), rel
        assert str(data.get("cmd", "")).strip(), rel
        assert str(data.get("output_extension", "")).strip(), rel
        cmd = str(data["cmd"])
        assert "{input}" in cmd, rel
        # Templates either write a single {output} or use a multi-output macro.
        assert "{output}" in cmd or re.search(r"\{(map_channel|map_streams)\s*:", cmd), rel


def test_new_professional_and_sound_daw_presets_present():
    templates = _load_all()
    names = {data["name"] for data in templates.values()}
    for expected in (
        "Web 1080p (H.264/AAC)",
        "Vertical 9:16 (1080x1920)",
        "ProRes 422 HQ 1080p",
        "DNxHR HQX 1080p",
        "XDCAM HD422 50 Mbps (MXF)",
        "Web / Streaming -14 LUFS",
        "Broadcast EBU R128 -23 LUFS WAV",
        "Video copy + PCM 48k/24 audio (MOV)",
        "All audio streams to stereo WAVs (48k/24)",
        "WAV 48k 24-bit Stereo",
    ):
        assert expected in names
