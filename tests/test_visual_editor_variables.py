from app.domain import cmd_macros
from app.domain.ffmpeg_params import PARAM_SECTIONS


def _param(key: str) -> dict:
    for section in PARAM_SECTIONS:
        for param in section["params"]:
            if param["key"] == key:
                return param
    raise AssertionError(f"missing param {key}")


def test_visual_editor_offers_codec_placeholders():
    codec = _param("-c:v")
    assert codec["type"] == "combo"
    for expected in (
        "{codec}",
        "{codec:hevc}",
        "{codec:av1}",
        "{codec:prores}",
        "{codec:dnxhd}",
        "{codec:cpu}",
    ):
        assert expected in codec["options"]
    for expected in ("{codec}", "{codec:hevc}", "{codec:av1}", "{codec:prores}"):
        assert expected in codec.get("examples", [])


def test_visual_editor_offers_bitrate_placeholder():
    for key in ("-b:v", "-maxrate", "-bufsize", "-minrate"):
        param = _param(key)
        assert "{bitrate}" in param.get("examples", []), key
        assert "{bitrate}" in str(param.get("placeholder", "")), key


def test_expand_runtime_resolves_codec_and_bitrate(monkeypatch, tmp_path):
    video = tmp_path / "clip.mp4"
    video.write_bytes(b"")
    monkeypatch.setattr(
        cmd_macros,
        "_codec_mapping",
        lambda ffmpeg_bin="": {
            "h264": "h264_videotoolbox",
            "hevc": "hevc_videotoolbox",
            "av1": "libsvtav1",
        },
    )
    monkeypatch.setattr(
        cmd_macros,
        "_probe_video_bitrate",
        lambda input_path, ffprobe_bin: "4665k",
    )
    cmd = (
        f"ffmpeg -y -i {video} -c:v {{codec}} -b:v {{bitrate}} "
        f"{tmp_path / 'out.mp4'}"
    )
    resolved = cmd_macros.expand_runtime(
        cmd, str(video), ffprobe_bin="/fake/ffprobe", ffmpeg_bin="/fake/ffmpeg"
    )
    assert "-c:v h264_videotoolbox" in resolved
    assert "-b:v 4665k" in resolved
    assert "{codec" not in resolved
    assert "{bitrate}" not in resolved


def test_expand_runtime_supports_hevc_and_fallback_bitrate(monkeypatch, tmp_path):
    video = tmp_path / "clip.mp4"
    video.write_bytes(b"")
    monkeypatch.setattr(
        cmd_macros,
        "_codec_mapping",
        lambda ffmpeg_bin="": {"h264": "libx264", "hevc": "libx265", "av1": "libsvtav1"},
    )
    monkeypatch.setattr(
        cmd_macros,
        "_probe_video_bitrate",
        lambda input_path, ffprobe_bin: "5000k",
    )
    resolved = cmd_macros.expand_runtime(
        "ffmpeg -i in.mp4 -c:v {codec:hevc} -b:v {bitrate} out.mp4",
        str(video),
    )
    assert "-c:v libx265" in resolved
    assert "-b:v 5000k" in resolved
