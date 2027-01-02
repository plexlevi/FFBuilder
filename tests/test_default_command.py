from app.domain.default_command import build_default_visual_command
from app.domain.ffmpeg_params import PARAM_SECTIONS


def _param(key: str) -> dict:
    for section in PARAM_SECTIONS:
        for param in section["params"]:
            if param["key"] == key:
                return param
    raise AssertionError(key)


def test_visual_defaults_use_hwaccel_auto_and_codec_placeholder():
    hw = _param("-hwaccel")
    codec = _param("-c:v")
    assert hw["enabled_default"] is True
    assert hw["default"] == "auto"
    assert codec["enabled_default"] is True
    assert codec["default"] == "{codec}"


def test_default_command_uses_actual_paths_and_codec_placeholder():
    assert build_default_visual_command(
        input_path="/tmp/in.mp4", output_path="/tmp/out.mp4"
    ) == "ffmpeg -y -hwaccel auto -i /tmp/in.mp4 -c:v {codec} /tmp/out.mp4"


def test_default_command_placeholders_and_quoting():
    assert build_default_visual_command() == (
        "ffmpeg -y -hwaccel auto -i {input} -c:v {codec} {output}"
    )
    assert build_default_visual_command(
        input_path="/tmp/in file.mp4", output_path="/tmp/out file.mp4"
    ) == (
        'ffmpeg -y -hwaccel auto -i "/tmp/in file.mp4" '
        '-c:v {codec} "/tmp/out file.mp4"'
    )
