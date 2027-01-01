from app.domain.crop_geometry import (
    center_crop,
    crop_filter_string,
    fit_aspect_crop,
    move_crop,
    normalize_crop,
    resize_centered_crop,
    resize_crop,
)


def test_normalize_crop_makes_size_even_and_clamps():
    assert normalize_crop(-10, -5, 101, 51, 1920, 1080) == (0, 0, 100, 50)
    assert normalize_crop(1900, 1070, 100, 100, 1920, 1080) == (1820, 980, 100, 100)


def test_move_crop_stays_inside_image():
    assert move_crop((100, 50, 800, 600), 2000, -100, 1920, 1080) == (
        1120,
        0,
        800,
        600,
    )


def test_fit_aspect_crop_centers_requested_ratio():
    rect = fit_aspect_crop((0, 0, 1920, 1080), 1920, 1080, 9 / 16)
    x, y, w, h = rect
    assert h == 1080
    assert w == 608
    assert x == (1920 - w) // 2
    assert y == 0
    assert abs(w / h - 9 / 16) < 0.01


def test_resize_crop_free_corner_and_edge():
    rect = resize_crop((100, 100, 500, 400), "se", 800, 700, 1920, 1080)
    assert rect == (100, 100, 700, 600)
    rect = resize_crop((100, 100, 500, 400), "nw", 50, 80, 1920, 1080)
    assert rect[0] == 50 and rect[1] == 80
    assert rect[2] == 550 and rect[3] == 420


def test_resize_crop_locked_aspect_keeps_ratio():
    original = (100, 100, 400, 400)
    rect = resize_crop(
        original, "se", 900, 500, 1920, 1080, aspect=16 / 9
    )
    x, y, w, h = rect
    assert x == 100 and y == 100
    assert abs(w / h - 16 / 9) < 0.03
    assert w > h


def test_crop_filter_string_order():
    assert crop_filter_string((552, 0, 816, 1080)) == "crop=816:1080:552:0"


def test_center_crop_keeps_size_and_centers():
    assert center_crop((20, 30, 400, 300), 1920, 1080) == (
        760,
        390,
        400,
        300,
    )


def test_resize_centered_crop_stays_centered():
    rect = resize_centered_crop((0, 0, 1920, 1080), "e", 1500, 0, 1920, 1080)
    x, y, w, h = rect
    assert x + w // 2 == 960
    assert abs((y + h / 2) - 540) <= 1
    assert w < 1920 and h == 1080


def test_resize_centered_crop_locked_aspect_stays_centered():
    rect = resize_centered_crop(
        (656, 0, 608, 1080), "e", 700, 0, 1920, 1080, aspect=9 / 16
    )
    x, y, w, h = rect
    assert abs(w / h - 9 / 16) < 0.02
    assert abs((x + w / 2) - 960) <= 1
    assert abs((y + h / 2) - 540) <= 1
