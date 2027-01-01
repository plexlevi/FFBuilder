import pytest

from app.domain.command_edit import insert_crop_filter


def test_insert_crop_simple_command():
    cmd = 'ffmpeg -y -i "in file.mp4" -c:v libx264 -c:a aac "out file.mp4"'
    new = insert_crop_filter(cmd, "crop=816:1080:552:0")
    assert new == (
        'ffmpeg -y -i "in file.mp4" -c:v libx264 -c:a aac '
        '-vf "crop=816:1080:552:0" "out file.mp4"'
    )


def test_insert_crop_prepends_existing_vf_and_replaces_crop():
    cmd = 'ffmpeg -y -i in.mp4 -vf "scale=-2:720" -c:v libx264 out.mp4'
    new = insert_crop_filter(cmd, "crop=816:1080:552:0")
    assert '-vf "crop=816:1080:552:0,scale=-2:720"' in new

    replaced = insert_crop_filter(new, "crop=100:200:10:20")
    assert '-vf "crop=100:200:10:20,scale=-2:720"' in replaced
    assert "816:1080" not in replaced


def test_insert_crop_into_filter_complex_chain():
    cmd = (
        'ffmpeg -y -i in.mp4 -filter_complex "[0:v]split[a][b];[a]scale=10:10[x];'
        '[b][x]overlay[outv]" -map "[outv]" -c:v libx264 out.mp4'
    )
    new = insert_crop_filter(cmd, "crop=816:1080:552:0")
    assert '[0:v]crop=816:1080:552:0,split[a][b]' in new


def test_insert_crop_replaces_copy_codec():
    cmd = "ffmpeg -y -i in.mp4 -c:v copy -c:a copy out.mp4"
    new = insert_crop_filter(cmd, "crop=100:200:10:20", encoder="h264_videotoolbox")
    assert "-c:v h264_videotoolbox" in new
    assert "-vf \"crop=100:200:10:20\"" in new

    remux = "ffmpeg -y -i in.mp4 -c copy out.mp4"
    new_remux = insert_crop_filter(remux, "crop=100:200:10:20", encoder="libx264")
    assert "-c:v libx264 -c:a copy" in new_remux


def test_insert_crop_rejects_empty_command():
    with pytest.raises(ValueError):
        insert_crop_filter("   ", "crop=1:2:0:0")
