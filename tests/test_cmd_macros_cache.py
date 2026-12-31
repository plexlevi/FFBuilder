import json
from types import SimpleNamespace

from app.domain import cmd_macros


def test_probe_streams_cache_and_macro_expansion(tmp_path, monkeypatch):
    media = tmp_path / "media.mp4"
    media.write_bytes(b"fake media")
    calls = []

    def fake_run(cmd, **kwargs):
        calls.append(list(cmd))
        return SimpleNamespace(
            returncode=0,
            stdout=json.dumps({
                "streams": [
                    {
                        "index": 0,
                        "codec_type": "video",
                        "codec_name": "h264",
                    },
                    {
                        "index": 1,
                        "codec_type": "audio",
                        "codec_name": "aac",
                        "channels": 2,
                        "channel_layout": "stereo",
                        "tags": {"language": "eng", "title": "English"},
                    },
                ]
            }),
        )

    cmd_macros._STREAM_CACHE.clear()
    monkeypatch.setattr(cmd_macros.subprocess, "run", fake_run)

    assert cmd_macros.get_audio_channels(str(media), "ffprobe") == [
        (0, 2, "stereo", "aac")
    ]
    out = cmd_macros.expand_map_streams(
        "ffmpeg -i {input} {map_streams: -c:a aac} {output}",
        str(media),
        "ffprobe",
    )
    assert "-map 0:a:0 -c:a aac" in out
    assert len(calls) == 1  # second call served from cache

    # Changing the file invalidates the cache key (mtime/size).
    media.write_bytes(b"fake media changed")
    cmd_macros.get_audio_channels(str(media), "ffprobe")
    assert len(calls) == 2


def test_input_and_output_placeholders_quote_paths():
    out = cmd_macros.expand_all(
        "ffmpeg -i {input} {output}.mp4",
        input_path="/tmp/a b/input.mp4",
        output_path="/tmp/a b/output.mp4",
        ffprobe_bin="ffprobe",
    )
    assert '"/tmp/a b/input.mp4"' in out
    assert '"/tmp/a b/output.mp4"' in out
