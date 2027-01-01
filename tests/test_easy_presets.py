from app.domain.command_size_estimator import (
    estimate_output_bytes as estimate_from_command,
    parse_command_params,
)
from app.gui_qt.easy.easy_presets import (
    EASY_IMAGE_FORMATS,
    EASY_FORMAT_TILES,
    EASY_PRESETS,
    EasyEncodeOptions,
    EasyEncodingTarget,
    build_preset_command,
    estimate_output_bytes,
    image_quality_scale,
    image_scale_percent,
    preset_by_id,
    preset_for_codec,
    tile_id_for_preset,
    tile_preset_id,
    video_codecs_for_preset,
)


def test_easy_tiles_have_one_image_tile_and_no_aac():
    tile_ids = [tile[0] for tile in EASY_FORMAT_TILES]
    preset_ids = {preset.id for preset in EASY_PRESETS}
    assert "m4a" not in tile_ids
    assert "m4a" not in preset_ids
    assert tile_ids.count("image") == 1
    for image_id in ("jpg", "png", "gif", "bmp", "tiff"):
        assert image_id not in tile_ids
        assert image_id in preset_ids
        assert tile_id_for_preset(image_id) == "image"
    assert tile_preset_id("image") == "jpg"


def test_old_m4a_setting_falls_back_to_audio():
    assert preset_by_id("m4a").id == "mp3"
    assert preset_by_id("m4a_audio").id == "mp3"


def test_image_codec_switching_updates_format():
    jpg = preset_by_id("jpg")
    assert video_codecs_for_preset(jpg) == EASY_IMAGE_FORMATS
    for fmt in EASY_IMAGE_FORMATS:
        assert preset_for_codec(jpg, fmt).id == fmt
        assert preset_for_codec(jpg, fmt).output_extension == fmt


def test_image_preset_commands_and_quality_scale():
    target = EasyEncodingTarget()
    jpg = build_preset_command(preset_by_id("jpg"), target)
    assert " -frames:v 1" in jpg and " -q:v " in jpg and " -an" in jpg
    assert "-vf" not in jpg  # 100% keeps original size
    png = build_preset_command(preset_by_id("png"), target)
    assert " -frames:v 1" in png and " -c:v png" in png
    half = build_preset_command(
        preset_by_id("bmp"),
        target,
        options=EasyEncodeOptions(image_scale_percent=50),
    )
    assert "-vf \"scale=trunc(iw*0.5/2)*2:-2\"" in half
    big = build_preset_command(
        preset_by_id("jpg"),
        target,
        options=EasyEncodeOptions(image_scale_percent=400),
    )
    assert "scale=trunc(iw*4/2)*2:-2" in big

    assert image_scale_percent(1) == 10
    assert image_scale_percent(500) == 400
    assert image_scale_percent("abc") == 100

    scales = [image_quality_scale(q) for q in (0, 30, 60, 100)]
    assert scales == sorted(scales, reverse=True)
    assert all(2 <= value <= 31 for value in scales)
    assert image_quality_scale(100) == 2
    assert image_quality_scale(0) == 31


def test_image_estimate_and_scale_percentage():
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
        options=EasyEncodeOptions(quality=60, image_scale_percent=50),
        source_width=1920,
        source_height=1080,
    )
    assert 0 < half < jpg

    cmd = build_preset_command(
        preset_by_id("jpg"),
        target,
        options=EasyEncodeOptions(quality=60, image_scale_percent=50),
    ).replace("{input}", "in.png").replace("{output}", "out.jpg")
    params = parse_command_params(cmd)
    assert params.output_extension == "jpg"
    info = {
        "__is_image": True,
        "path": "in.png",
        "resolution": "1920x1080",
        "size": "3.0 MB",
    }
    est_half = estimate_from_command(params, info)
    cmd_full = build_preset_command(
        preset_by_id("jpg"),
        target,
        options=EasyEncodeOptions(quality=60, image_scale_percent=100),
    ).replace("{input}", "in.png").replace("{output}", "out.jpg")
    est_full = estimate_from_command(parse_command_params(cmd_full), info)
    assert 0 < est_half < est_full
