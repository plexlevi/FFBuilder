from app.domain.video_cut import (
    CutSegment,
    build_cut_list_content,
    build_fast_cut_command,
    build_precise_cut_command,
    delete_segment,
    format_timecode,
    move_segment,
    split_at_source_time,
    total_duration,
    trim_segment,
    write_cut_list_file,
)


def test_format_timecode():
    assert format_timecode(0) == "00:00:00.000"
    assert format_timecode(65.1234) == "00:01:05.123"
    assert format_timecode(3661.5) == "01:01:01.500"


def test_split_at_source_time_selects_right_segment():
    segments = [CutSegment(0.0, 8.0)]
    result, idx = split_at_source_time(segments, 3.0)
    assert [(s.start, s.end) for s in result] == [(0.0, 3.0), (3.0, 8.0)]
    assert idx == 1
    # Too close to an edge -> no split.
    same, none_idx = split_at_source_time(result, 0.01)
    assert none_idx is None and same == result


def test_trim_segment_clamps_and_keeps_minimum():
    segments = [CutSegment(0.0, 8.0)]
    trimmed = trim_segment(segments, 0, -2.0, 99.0, 8.0)
    assert trimmed[0] == CutSegment(0.0, 8.0)
    short = trim_segment(segments, 0, 5.0, 5.001, 8.0)
    assert short[0].start == 5.0
    assert abs((short[0].end - short[0].start) - 0.05) < 1e-6


def test_move_delete_and_total_duration():
    segments = [CutSegment(0, 2), CutSegment(2, 5), CutSegment(5, 6)]
    moved = move_segment(segments, 2, -2)
    assert [(s.start, s.end) for s in moved] == [(5, 6), (0, 2), (2, 5)]
    assert total_duration(moved) == 6.0
    deleted = delete_segment(moved, 1)
    assert [(s.start, s.end) for s in deleted] == [(5, 6), (2, 5)]


def test_cut_list_and_fast_command(tmp_path):
    source = tmp_path / "in file.mp4"
    source.write_bytes(b"x")
    segments = [CutSegment(0.5, 2.0), CutSegment(3.0, 4.25)]
    content = build_cut_list_content(source, segments)
    assert f"file '{source.resolve().as_posix()}'" in content
    assert "inpoint 0.500" in content
    assert "outpoint 4.250" in content
    list_path = write_cut_list_file(source, segments, directory=tmp_path / "lists")
    assert list_path.exists() and list_path.parent.name == "lists"
    cmd = build_fast_cut_command(list_path, tmp_path / "out.mp4")
    assert "-f concat -safe 0" in cmd
    assert "-c copy" in cmd
    assert "out.mp4" in cmd


def test_precise_cut_command_with_and_without_audio(tmp_path):
    source = tmp_path / "in.mp4"
    source.write_bytes(b"x")
    segments = [CutSegment(0.0, 1.5), CutSegment(2.0, 3.0)]
    cmd = build_precise_cut_command(source, segments, tmp_path / "out.mp4", has_audio=True)
    assert "[0:v]trim=start=0.000:end=1.500,setpts=PTS-STARTPTS[v0]" in cmd
    assert "[0:a]atrim=start=2.000:end=3.000,asetpts=PTS-STARTPTS[a1]" in cmd
    assert "concat=n=2:v=1:a=1[outv][outa]" in cmd
    assert '-map "[outv]" -map "[outa]"' in cmd
    assert "-c:v libx264" in cmd
    assert "-movflags +faststart" in cmd

    cmd_silent = build_precise_cut_command(
        source, segments, tmp_path / "out.mp4", has_audio=False
    )
    assert "concat=n=2:v=1:a=0[outv]" in cmd_silent
    assert "atrim=" not in cmd_silent
    assert " -an" in cmd_silent
