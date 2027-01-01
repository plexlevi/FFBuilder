from app.services.media.content_aspect import analyze_frames


def _frame(width, height, painter):
    data = bytearray(width * height)
    for y in range(height):
        for x in range(width):
            data[y * width + x] = max(0, min(255, painter(x, y)))
    return bytes(data)


def test_detect_black_pillarbox_content_aspect():
    width, height = 160, 90
    # 9:16-like vertical region inside a 16:9 frame: x=50..100 (50x90)
    def paint(x, y):
        if 50 <= x < 100:
            return 60 + ((x * 7 + y * 13) % 160)
        return 0
    frames = [_frame(width, height, paint) for _ in range(3)]
    result = analyze_frames(
        frames, width, height, source_width=1280, source_height=720
    )
    assert result["method"] == "black-bars"
    assert result["content_x"] == 400
    assert result["content_width"] == 400
    assert result["content_height"] == 720
    assert abs(result["aspect"] - 400 / 720) < 0.02
    assert result["ratio"] == "5:9" or result["ratio"] == "9:16"


def test_detect_blurred_pillarbox_content_aspect():
    width, height = 160, 90
    # Sharp 3:4 content in the center (60x90 => x=50..110); sides are flat
    # blurred background (luma 100) with a clear boundary.
    def paint(x, y):
        if 50 <= x < 110:
            return 40 + (x % 16) + (y % 8)
        return 100
    frames = [_frame(width, height, paint) for _ in range(3)]
    result = analyze_frames(
        frames, width, height, source_width=1280, source_height=720
    )
    assert result["method"] == "detail-bars"
    assert result["content_width"] == 480
    assert result["content_height"] == 720
    assert result["ratio"] == "2:3"


def test_detect_letterbox_black_bars():
    width, height = 160, 90
    # 16:9 content inside a vertical 9:16 frame: y=25..65 (height 40)
    def paint(x, y):
        if 25 <= y < 65:
            return 50 + ((x * 5 + y * 9) % 180)
        return 0
    frames = [_frame(width, height, paint) for _ in range(3)]
    result = analyze_frames(
        frames, width, height, source_width=720, source_height=1280
    )
    assert result["method"] == "black-bars"
    assert result["content_x"] == 0
    assert result["content_width"] == 720
    assert result["content_y"] > 0
    assert result["content_height"] < 1280
    assert result["bars"]["top"] > 0
    assert result["bars"]["bottom"] > 0
