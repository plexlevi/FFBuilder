from app.gui_qt.easy.easy_presets import (
    EASY_FORMAT_TILES,
    EASY_PRESETS,
    EasyEncodeOptions,
    EasyEncodingTarget,
    build_preset_command,
    estimate_output_bytes,
    image_quality_scale,
    preset_by_id,
    tile_id_for_preset,
    tile_preset_id,
)


def test_easy_tiles_have_images_and_no_aac_tile():
    tile_ids = [tile[0] for tile in EASY_FORMAT_TILES]
    preset_ids = {preset.id for preset in EASY_PRESETS}
    assert "m4a" not in tile_ids
    assert "m4a" not in preset_ids
    for image_id in ("jpg", "png", "gif", "bmp", "tiff"):
        assert image_id in tile_ids
        assert image_id in preset_ids
        assert tile_preset_id(image_id) == image_id
        assert tile_id_for_preset(image_id) == image_id


def test_old_m4a_setting_falls_back_to_audio():
    assert preset_by_id("m4a").id == "mp3"
    assert preset_by_id("m4a_audio").id == "mp3"


def test_image_preset_commands_and_quality_scale():
    target = EasyEncodingTarget()
    jpg = build_preset_command(preset_by_id("jpg"), target)
    assert " -frames:v 1" in jpg and " -q:v " in jpg and " -an" in jpg
    png = build_preset_command(preset_by_id("png"), target)
    assert " -frames:v 1" in png and " -c:v png" in png
    bmp = build_preset_command(
        preset_by_id("bmp"), target, options=EasyEncodeOptions(resolution="720p")
    )
    assert "-vf \"scale=-2:'min(720,ih)'\"" in bmp

    scales = [image_quality_scale(q) for q in (0, 30, 60, 100)]
    assert scales == sorted(scales, reverse=True)
    assert all(2 <= value <= 31 for value in scales)
    assert image_quality_scale(100) == 2
    assert image_quality_scale(0) == 31


def test_image_estimate_without_duration():
    target = EasyEncodingTarget()
    jpg = estimate_output_bytes(
        preset_by_id("jpg"),
        target,
        options=EasyEncodeOptions(quality=60),
        source_width=1920,
        source_height=1080,
    )
    png = estimate_output_bytes(
        preset_by_id("png"),
        target,
        source_width=1920,
        source_height=1080,
    )
    assert jpg > 0
    assert png > jpg
    half = estimate_output_bytes(
        preset_by_id("jpg"),
        target,
        options=EasyEncodeOptions(resolution="720p"),
        source_width=1920,
        source_height=1080,
    )
    assert 0 < half < jpg
