from app.domain import cmd_macros


def test_invalidate_bitrate_cache_for_one_path():
    cmd_macros._PROBE_BITRATE_CACHE.clear()
    try:
        cmd_macros._PROBE_BITRATE_CACHE[("a.mp4", 1, 10)] = "1000k"
        cmd_macros._PROBE_BITRATE_CACHE[("b.mp4", 2, 20)] = "2000k"
        cmd_macros.invalidate_bitrate_cache("a.mp4")
        assert ("a.mp4", 1, 10) not in cmd_macros._PROBE_BITRATE_CACHE
        assert cmd_macros._PROBE_BITRATE_CACHE[("b.mp4", 2, 20)] == "2000k"
        cmd_macros.invalidate_bitrate_cache()
        assert not cmd_macros._PROBE_BITRATE_CACHE
    finally:
        cmd_macros._PROBE_BITRATE_CACHE.clear()
