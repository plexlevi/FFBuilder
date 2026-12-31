from app.domain.video_concat import (
    build_concat_command,
    build_concat_list_content,
    is_video_path,
    write_concat_list_file,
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
