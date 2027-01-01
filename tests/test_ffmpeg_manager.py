from types import SimpleNamespace

from app.services.ffmpeg import manager as fm


def _write_fake_bin(tmp_path, name):
    path = tmp_path / name
    path.write_text("fake", encoding="utf-8")
    return str(path)


def test_ffmpeg_capabilities_detects_missing_and_full_filters(tmp_path, monkeypatch):
    filters_output = """\
Filters:
  T.. = Timeline support
  .S. = Slice threading
  ------
 T. boxblur          V->V       Blur the input.
 TS overlay          VV->V      Overlay.
"""
    calls = {"filters": filters_output, "version": "ffmpeg version 9.1 test"}

    def fake_run(args, **kwargs):
        if "-filters" in args:
            return SimpleNamespace(returncode=0, stdout=calls["filters"], stderr="")
        if "-version" in args:
            return SimpleNamespace(returncode=0, stdout=calls["version"], stderr="")
        return SimpleNamespace(returncode=1, stdout="", stderr="")

    monkeypatch.setattr(fm.subprocess, "run", fake_run)

    bin1 = _write_fake_bin(tmp_path, "ffmpeg_limited")
    caps = fm.ffmpeg_capabilities(bin1)
    assert caps["zscale"] is False
    assert caps["subtitles"] is False
    assert caps["full"] is False
    assert caps["drawtext"] is False
    assert caps["missing"] == ["zscale", "subtitles", "drawtext"]
    assert "boxblur" in caps["filters"]
    assert "ffmpeg version 9.1 test" in caps["version"]

    calls["filters"] = filters_output + (
        " .. zscale           V->V       Scale.\n"
        " .. subtitles        V->V       Render subtitles.\n"
        " T. drawtext         V->V       Draw text.\n"
    )
    bin2 = _write_fake_bin(tmp_path, "ffmpeg_full")
    caps2 = fm.ffmpeg_capabilities(bin2)
    assert caps2["zscale"] and caps2["subtitles"] and caps2["drawtext"] and caps2["full"]
    assert caps2["missing"] == []


def test_download_urls_point_to_full_builds():
    assert "martin-riedl.de" in fm._DOWNLOAD_URLS["Darwin"]["ffmpeg"]
    assert "/macos/" in fm._DOWNLOAD_URLS["Darwin"]["ffmpeg"]
    assert fm._MACOS_BUILD_ARCH in ("arm64", "amd64")
    win_url = fm._DOWNLOAD_URLS["Windows"]["ffmpeg"].lower()
    assert "btbn" in win_url or "full" in win_url
    assert "essentials" not in win_url
