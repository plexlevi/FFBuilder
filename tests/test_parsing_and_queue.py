from app.gui_qt.main_window_parts.parsing import (
    _EtaEstimator,
    parse_ffmpeg_duration_seconds,
    parse_ffmpeg_time_seconds,
    resolve_stderr_progress_update,
)
from app.gui_qt.main_window_parts.queue_helpers import (
    _ConversionQueueItem,
    apply_queue_item_finish_state,
    get_next_waiting_queue_item,
    queue_has_error_items,
)


def test_progress_parsing_and_update():
    sample = "Duration: 00:00:10.00\nout_time_ms=5000000\nspeed=1.5x\n"
    assert parse_ffmpeg_duration_seconds(sample) == 10.0
    assert parse_ffmpeg_time_seconds(sample) == 5.0

    result = resolve_stderr_progress_update(
        "out_time_ms=5000000\nspeed=1.5x\n",
        10.0,
        _EtaEstimator(),
    )
    assert result["progress_percent"] == 50
    assert "50" in result["status_text"]


def test_queue_item_status_helpers():
    item = _ConversionQueueItem(
        queue_id=1,
        label="clip.mp4",
        input_path="/tmp/clip.mp4",
        output_path="/tmp/clip_conv.mp4",
        command="ffmpeg -y -i /tmp/clip.mp4 /tmp/clip_conv.mp4",
        duration_seconds=4.0,
    )
    assert item.status == "Waiting"
    assert get_next_waiting_queue_item([item]) is item
    assert queue_has_error_items([item]) is False

    result = apply_queue_item_finish_state(item, 0, False)
    assert item.status == "Done"
    assert result["start_next_queue"] is True
    assert get_next_waiting_queue_item([item]) is None
