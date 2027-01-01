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
        "!Levi",
        "Basic Video",
        "Basic Audio",
        "Images",
        "Professional",
        "Video sound",
        "DAW",
        "Subtitles",
        "Timecode",
        "Review Proxy",
    }
    assert categories == expected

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
        "HDR10 HEVC 10-bit (HDR master)",
        "HDR / Dolby Vision → SDR 1080p (tone map)",
        "Broadcast ATSC A/85 -24 LKFS",
        "5.1 → Stereo ITU stem (48k/24 WAV)",
        "Vertical 9:16 blurred background",
        "Burn sidecar subtitles (MP4)",
        "Embed subtitles as mov_text (MP4)",
        "Extract first subtitle to SRT",
        "Burn timecode — top center",
        "Fix corrupt H264",
        "ProTools",
        "Extract all audio to mono WAVs",
        "Review Proxy H.264 720p",
        "ProRes 422 Proxy 720p",
    ):
        assert expected in names


def test_subtitle_and_watermark_macros(tmp_path):
    from app.domain.cmd_macros import (
        expand_all,
        expand_burn_subtitles,
        expand_watermark_image,
        watermark_image_path,
    )

    video = tmp_path / "clip.mp4"
    video.write_bytes(b"")
    sidecar = tmp_path / "clip.srt"
    sidecar.write_text("1\n00:00:00,000 --> 00:00:01,000\nHi\n", encoding="utf-8")
    cmd = expand_burn_subtitles(
        "ffmpeg -i {input} {burn_subtitles} -c:v libx264 {output}", str(video)
    )
    assert f"subtitles='{sidecar.as_posix()}'" in cmd

    other = tmp_path / "other.mp4"
    other.write_bytes(b"")
    plain = expand_burn_subtitles(
        "ffmpeg -i {input} {burn_subtitles} {output}", str(other)
    )
    assert "subtitles=" not in plain

    wm_path = watermark_image_path()
    assert wm_path.exists()
    wm_cmd = expand_watermark_image("ffmpeg -i {input} -i {watermark_image} {output}")
    assert str(wm_path) in wm_cmd

    expanded = expand_all(
        "ffmpeg -i {input} {burn_subtitles} {output}",
        input_path=str(video),
        output_path=str(tmp_path / "out.mp4"),
    )
    assert "subtitles=" in expanded


def test_burn_timecode_macro_uses_probed_fps_and_source_timecode(tmp_path, monkeypatch):
    from types import SimpleNamespace
    from app.domain import cmd_macros

    video = tmp_path / "clip.mp4"
    video.write_bytes(b"video")
    ffprobe = str(tmp_path / "ffprobe")

    def fake_run(args, **kwargs):
        assert "-select_streams" in args
        payload = {
            "streams": [
                {
                    "avg_frame_rate": "30000/1001",
                    "r_frame_rate": "30000/1001",
                    "tags": {},
                }
            ],
            "format": {"tags": {"TIMECODE": "01:02:03:04"}},
        }
        import json
        return SimpleNamespace(returncode=0, stdout=json.dumps(payload), stderr="")

    monkeypatch.setattr(cmd_macros.subprocess, "run", fake_run)
    cmd = cmd_macros.expand_all(
        "ffmpeg -i {input} {burn_timecode:top-left} {output}",
        input_path=str(video),
        output_path=str(tmp_path / "out.mp4"),
        ffprobe_bin=ffprobe,
    )
    assert "drawtext=" in cmd
    assert "r=30000/1001" in cmd
    assert "timecode='01\\:02\\:03\\:04'" in cmd
    assert "Tuffy-Regular.ttf" in cmd
    assert "x=24:y=24" in cmd
    assert "fontsize=48" in cmd
    assert "boxcolor=black@0.3" in cmd
    assert ":borderw=" not in cmd and "bordercolor" not in cmd
    assert "zscale" not in cmd

    # top-center is the default position
    cmd_center = cmd_macros.expand_all(
        "ffmpeg -i {input} {burn_timecode} {output}",
        input_path=str(video),
        output_path=str(tmp_path / "out2.mp4"),
        ffprobe_bin=ffprobe,
    )
    assert "x=(w-text_w)/2:y=24" in cmd_center
    assert "fontsize=48" in cmd_center


def test_overlay_presets_use_source_bitrate_and_hardware_codec():
    base = DEFAULT_DIR
    for rel in (
        "Timecode/burn_timecode_top_left.json",
        "Timecode/burn_timecode_top_center.json",
        "Timecode/burn_timecode_top_right.json",
        "Subtitles/burn_sidecar_subs_mp4.json",
    ):
        cmd = json.loads((base / rel).read_text(encoding="utf-8"))["cmd"]
        assert "-c:v {codec}" in cmd, rel
        assert "-b:v {bitrate}" in cmd, rel
        assert "-crf" not in cmd, rel
        assert "-preset" not in cmd, rel


def test_bitrate_macro_probes_video_bitrate(tmp_path, monkeypatch):
    from types import SimpleNamespace
    from app.domain import cmd_macros

    video = tmp_path / "clip.mp4"
    video.write_bytes(b"video")

    def fake_run(args, **kwargs):
        payload = {
            "streams": [
                {"codec_type": "video", "bit_rate": "4665000"},
                {"codec_type": "audio", "bit_rate": "192000"},
            ],
            "format": {"bit_rate": "4857000"},
        }
        import json as _json
        return SimpleNamespace(returncode=0, stdout=_json.dumps(payload), stderr="")

    monkeypatch.setattr(cmd_macros.subprocess, "run", fake_run)
    cmd = cmd_macros.expand_all(
        "ffmpeg -i {input} -c:v libx264 -b:v {bitrate} {output}",
        input_path=str(video),
        output_path=str(tmp_path / "out.mp4"),
        ffprobe_bin=str(tmp_path / "ffprobe"),
    )
    assert "-b:v 4665k" in cmd
    assert "{bitrate}" not in cmd


def test_codec_macro_uses_gpu_mapping_and_explicit_fallback(monkeypatch):
    from app.domain import cmd_macros

    monkeypatch.setattr(
        cmd_macros,
        "_codec_mapping",
        lambda ffmpeg_bin="": {
            "h264": "h264_videotoolbox",
            "hevc": "hevc_videotoolbox",
            "av1": "libsvtav1",
        },
    )
    cmd = cmd_macros.expand_all(
        "ffmpeg -i {input} -c:v {codec} -c:v {codec:hevc} -c:v {codec:av1} -c:v {codec:libx264} -c:v {codec:cpu} "
        "-c:v {codec:prores} -c:v {codec:dnxhd} -c:v {codec:mpeg2video} -c:v {codec:png} {output}",
        input_path="in.mp4",
        output_path="out.mp4",
    )
    assert "-c:v h264_videotoolbox" in cmd
    assert "-c:v hevc_videotoolbox" in cmd
    assert "-c:v libsvtav1" in cmd
    assert "-c:v libx264" in cmd
    assert "-c:v prores_ks" in cmd
    assert "-c:v dnxhd" in cmd
    assert "-c:v mpeg2video" in cmd
    assert "-c:v png" in cmd
    assert "{codec" not in cmd

    monkeypatch.setattr(
        cmd_macros,
        "_codec_mapping",
        lambda ffmpeg_bin="": {"h264": "libx264", "hevc": "libx265", "av1": "libsvtav1"},
    )
    cpu_cmd = cmd_macros.expand_codec("{codec} {codec:hevc} {codec:av1}", "/fake/ffmpeg")
    assert cpu_cmd == "libx264 libx265 libsvtav1"


def test_all_video_codecs_in_default_presets_use_placeholders():
    templates = _load_all()
    raw_forbidden = {
        "libx264", "libx265", "h264_videotoolbox", "hevc_videotoolbox",
        "prores_ks", "dnxhd", "mpeg2video", "png",
    }
    for rel, data in templates.items():
        cmd = str(data.get("cmd", ""))
        for match in re.finditer(r"-c:v\s+(\S+)", cmd):
            token = match.group(1)
            assert token == "copy" or token.startswith("{codec"), (rel, token)
            assert token not in raw_forbidden, (rel, token)
        assert "-hwaccel videotoolbox" not in cmd, rel
