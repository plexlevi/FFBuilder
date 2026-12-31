from app.domain.video_concat import (
    build_concat_command,
    build_concat_list_content,
    is_video_path,
    write_concat_list_file,
)
from app.gui_qt.main_window_parts.template_output_helpers import (
    compute_output_path_with_suffix,
    find_available_output_path,
)


def test_is_video_path():
    assert is_video_path("/tmp/a.mp4")
    assert is_video_path("/tmp/a.MOV")
    assert is_video_path("/tmp/a.mkv")
    assert not is_video_path("/tmp/a.mp3")
    assert not is_video_path("/tmp/a.jpg")


def test_concat_list_content_escapes_quotes_and_uses_posix_paths(tmp_path):
    clip = tmp_path / "it's a clip.mp4"
    clip.write_bytes(b"x")
    content = build_concat_list_content([clip])
    expected_path = clip.resolve().as_posix().replace("'", "'\\''")
    assert content == f"file '{expected_path}'\n"


def test_write_concat_list_file_requires_two_inputs(tmp_path):
    one = tmp_path / "one.mp4"
    two = tmp_path / "two.mp4"
    one.write_bytes(b"1")
    two.write_bytes(b"2")
    list_path = write_concat_list_file([one, two], directory=tmp_path / "lists")
    assert list_path.exists()
    assert list_path.parent == tmp_path / "lists"
    lines = list_path.read_text(encoding="utf-8").splitlines()
    assert len(lines) == 2
    assert lines[0].startswith("file '")


def test_build_concat_command_quotes_and_copies(tmp_path):
    list_path = tmp_path / "list with space.txt"
    output_path = tmp_path / "out file.mp4"
    cmd = build_concat_command(list_path, output_path)
    assert "-f concat -safe 0 -i" in cmd
    assert '-c copy "' in cmd
    assert f'"{list_path}"' in cmd
    assert f'"{output_path}"' in cmd


def test_concat_output_always_has_suffix_and_never_overwrites(tmp_path):
    first = tmp_path / "clip_025.mp4"
    second = tmp_path / "clip_322.mp4"
    first.write_bytes(b"1")
    second.write_bytes(b"2")

    base = compute_output_path_with_suffix(str(first), "mp4", "_concat")
    assert base == str(tmp_path / "clip_025_concat.mp4")
    assert find_available_output_path(base, reserved=[str(first), str(second)]) == base

    # Existing file must not be overwritten; next free _concat_001 name is used.
    (tmp_path / "clip_025_concat.mp4").write_bytes(b"existing")
    assert find_available_output_path(base, reserved=[str(first), str(second)]) == str(
        tmp_path / "clip_025_concat_001.mp4"
    )
