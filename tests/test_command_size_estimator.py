from app.domain.command_size_estimator import (
    estimate_output_bytes,
    parse_command_params,
)


INFO = {
    "__duration_seconds": 60.0,
    "resolution": "1920x1080",
    "fps": "30",
    "video_bitrate": "5000 kb/s",
    "audio_bitrate": "192 kb/s",
    "bitrate": "5192 kb/s",
    "audio": "AAC, 48000 Hz, stereo",
    "audio_channels": "2",
    "audio_channel_layout": "stereo",
    "audio_sample_rate": "48000 Hz",
    "size": "60.0 MB",
}


def _est(command: str, info: dict | None = None) -> int:
    return estimate_output_bytes(
        parse_command_params(command), info if info is not None else INFO
    )


def test_explicit_video_and_audio_bitrate():
    cmd = (
        "ffmpeg -y -i in.mp4 -c:v libx264 -b:v 5000k "
        "-c:a aac -b:a 192k out.mp4"
    )
    expected = int((5000 + 192) * 1000 / 8 * 60)
    assert _est(cmd) == expected


def test_stream_copy_uses_source_bitrates():
    info = dict(INFO, video_bitrate="504 kb/s", audio_bitrate="123 kb/s", bitrate="627 kb/s")
    cmd = "ffmpeg -y -i in.mp4 -c copy out.mp4"
    assert _est(cmd, info) == int((504 + 123) * 1000 / 8 * 60)


def test_crf_scale_and_fps_change_estimate():
    base_cmd = (
        "ffmpeg -y -i in.mp4 -c:v libx264 -crf 20 "
        "-c:a aac -b:a 192k out.mp4"
    )
    small_cmd = (
        'ffmpeg -y -i in.mp4 -vf "scale=-1:720" -r 25 '
        "-c:v libx264 -crf 20 -c:a aac -b:a 192k out.mp4"
    )
    base = _est(base_cmd)
    small = _est(small_cmd)
    assert base > 0
    assert 0 < small < base


def test_trim_reduces_duration():
    full = _est("ffmpeg -y -i in.mp4 -c:v libx264 -b:v 5000k -c:a aac -b:a 192k out.mp4")
    trimmed = _est(
        "ffmpeg -y -ss 10 -t 5 -i in.mp4 -c:v libx264 -b:v 5000k -c:a aac -b:a 192k out.mp4"
    )
    assert trimmed == int(full * 5 / 60)


def test_audio_only_and_maps_and_pcm():
    mp3 = "ffmpeg -y -i in.mp4 -map 0:a:0? -c:a libmp3lame -b:a 192k out.mp3"
    assert _est(mp3) == int(192_000 * 60 / 8)

    wav = "ffmpeg -y -i in.mp4 -vn -c:a pcm_s24le -ar 48000 -ac 2 out.wav"
    assert _est(wav) == int(48000 * 24 * 2 * 60 / 8)


def test_unknown_inputs_and_concat_return_zero():
    assert _est("") == 0
    assert _est("ffmpeg -y -f concat -safe 0 -i list.txt -c copy out.mp4") == 0
    assert estimate_output_bytes(parse_command_params("ffmpeg -i in.mp4 out.mp4"), {"__duration_seconds": 0.0}) == 0


def test_image_output_estimate_same_format_png_and_resize():
    info = {
        "__is_image": True,
        "path": "/tmp/photo.jpg",
        "resolution": "1920x1080",
        "size": "500.0 KB",
    }
    same = _est("ffmpeg -y -i in.jpg -frames:v 1 -q:v 2 out.jpg", info)
    assert same == int(500 * 1024)

    png = _est("ffmpeg -y -i in.jpg -frames:v 1 -c:v png out.png", info)
    assert png > same

    small = _est(
        'ffmpeg -y -i in.jpg -frames:v 1 -vf "scale=-1:720" -q:v 2 out.jpg',
        info,
    )
    assert 0 < small < same

    bmp = _est("ffmpeg -y -i in.jpg -frames:v 1 out.bmp", info)
    assert bmp >= 1920 * 1080 * 3
