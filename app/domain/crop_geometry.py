"""Geometry helpers for the interactive crop editor.

All rectangles are integer ``(x, y, width, height)`` tuples in source frame
pixels. Crop width/height are kept even so common yuv420p encoders accept the
resulting filter without extra ``pad``/``scale`` tweaks.
"""

from __future__ import annotations


def _even(value: float, minimum: int = 2) -> int:
    number = int(round(float(value)))
    if number < minimum:
        number = minimum
    if number % 2:
        number -= 1
    if number < minimum:
        number = minimum
    if number % 2 and number >= minimum + 1:
        number += 1
    return number


def _max_even(limit: int, minimum: int = 2) -> int:
    value = int(limit)
    if value < minimum:
        return max(1, value)
    if value % 2:
        value -= 1
    return max(minimum, value)


def normalize_crop(
    x: float,
    y: float,
    width: float,
    height: float,
    image_width: int,
    image_height: int,
    *,
    min_size: int = 2,
) -> tuple[int, int, int, int]:
    """Clamp a crop rectangle to the image and make its size even."""
    iw = max(1, int(image_width))
    ih = max(1, int(image_height))
    min_even = max(2, int(min_size) + (int(min_size) % 2))

    max_w = _max_even(iw, min_even)
    max_h = _max_even(ih, min_even)
    w = min(_even(width, min_even), max_w)
    h = min(_even(height, min_even), max_h)
    w = max(2 if iw >= 2 else iw, w)
    h = max(2 if ih >= 2 else ih, h)
    w = min(w, max_w)
    h = min(h, max_h)

    ix = int(round(float(x)))
    iy = int(round(float(y)))
    ix = max(0, min(ix, max(0, iw - w)))
    iy = max(0, min(iy, max(0, ih - h)))
    return ix, iy, w, h


def move_crop(
    rect: tuple[int, int, int, int],
    dx: float,
    dy: float,
    image_width: int,
    image_height: int,
) -> tuple[int, int, int, int]:
    x, y, w, h = normalize_crop(*rect, image_width, image_height)
    ix = max(0, min(int(round(x + dx)), max(0, int(image_width) - w)))
    iy = max(0, min(int(round(y + dy)), max(0, int(image_height) - h)))
    return ix, iy, w, h


def center_crop(
    rect: tuple[int, int, int, int],
    image_width: int,
    image_height: int,
) -> tuple[int, int, int, int]:
    """Keep the crop size but place the rectangle in the image center."""
    x, y, w, h = normalize_crop(*rect, image_width, image_height)
    nx = (int(image_width) - w) / 2.0
    ny = (int(image_height) - h) / 2.0
    return normalize_crop(nx, ny, w, h, image_width, image_height)


def resize_centered_crop(
    rect: tuple[int, int, int, int],
    handle: str,
    mouse_x: float,
    mouse_y: float,
    image_width: int,
    image_height: int,
    *,
    aspect: float | None = None,
    min_size: int = 2,
) -> tuple[int, int, int, int]:
    """Resize *rect* symmetrically around the image center.

    Dragging any edge/corner scales opposite sides equally, and the crop
    rectangle stays centered in the frame.
    """
    iw = max(1, int(image_width))
    ih = max(1, int(image_height))
    x, y, cur_w, cur_h = normalize_crop(*rect, iw, ih, min_size=min_size)
    handle = str(handle or "").lower()
    sx = 1 if "e" in handle else (-1 if "w" in handle else 0)
    sy = 1 if "s" in handle else (-1 if "n" in handle else 0)
    cx = iw / 2.0
    cy = ih / 2.0
    max_w = float(_max_even(iw, min_size))
    max_h = float(_max_even(ih, min_size))

    new_w = float(cur_w)
    new_h = float(cur_h)
    if sx:
        new_w = max(float(min_size), 2.0 * abs(float(mouse_x) - cx))
    if sy:
        new_h = max(float(min_size), 2.0 * abs(float(mouse_y) - cy))

    if aspect and aspect > 0:
        if sx and sy:
            if new_w / max(new_h, 1e-6) > aspect:
                new_h = new_w / aspect
            else:
                new_w = new_h * aspect
        elif sx:
            new_h = new_w / aspect
        elif sy:
            new_w = new_h * aspect
        # Fit the locked ratio inside the centered max rectangle.
        if new_w > max_w:
            new_w = max_w
            new_h = new_w / aspect
        if new_h > max_h:
            new_h = max_h
            new_w = new_h * aspect
    else:
        new_w = min(new_w, max_w)
        new_h = min(new_h, max_h)

    w_even = min(_even(new_w, min_size), int(max_w))
    h_even = min(_even(new_h, min_size), int(max_h))
    if aspect and aspect > 0:
        # Correct slight even-rounding drift while staying within limits.
        if w_even / max(h_even, 1) > aspect * 1.02:
            h_even = min(_even(w_even / aspect, min_size), int(max_h))
        elif w_even / max(h_even, 1) < aspect / 1.02:
            w_even = min(_even(h_even * aspect, min_size), int(max_w))

    nx = (iw - w_even) / 2.0
    ny = (ih - h_even) / 2.0
    return normalize_crop(nx, ny, w_even, h_even, iw, ih, min_size=min_size)


def fit_aspect_crop(
    rect: tuple[int, int, int, int],
    image_width: int,
    image_height: int,
    aspect: float | None,
) -> tuple[int, int, int, int]:
    """Fit *rect* to *aspect* (width/height) while keeping its center."""
    x, y, w, h = normalize_crop(*rect, image_width, image_height)
    if not aspect or aspect <= 0:
        return x, y, w, h

    cx = x + w / 2.0
    cy = y + h / 2.0
    if (w / max(h, 1)) > aspect:
        nw = h * aspect
        nh = float(h)
    else:
        nw = float(w)
        nh = w / aspect
    nw = min(nw, float(max(2, image_width)))
    nh = min(nh, float(max(2, image_height)))
    nx = cx - nw / 2.0
    ny = cy - nh / 2.0
    return normalize_crop(nx, ny, nw, nh, image_width, image_height)


def resize_crop(
    rect: tuple[int, int, int, int],
    handle: str,
    mouse_x: float,
    mouse_y: float,
    image_width: int,
    image_height: int,
    *,
    aspect: float | None = None,
    min_size: int = 2,
) -> tuple[int, int, int, int]:
    """Resize *rect* by dragging one of its 8 *handle* names."""
    iw = max(1, int(image_width))
    ih = max(1, int(image_height))
    x, y, w, h = normalize_crop(*rect, iw, ih, min_size=min_size)
    left, top, right, bottom = x, y, x + w, y + h
    mx = max(0.0, min(float(mouse_x), float(iw)))
    my = max(0.0, min(float(mouse_y), float(ih)))
    handle = str(handle or "").lower()

    sx = 1 if "e" in handle else (-1 if "w" in handle else 0)
    sy = 1 if "s" in handle else (-1 if "n" in handle else 0)

    if aspect and aspect > 0 and (sx or sy):
        if sx and sy:
            anchor_x = float(left if sx > 0 else right)
            anchor_y = float(top if sy > 0 else bottom)
            max_w = (iw - anchor_x) if sx > 0 else anchor_x
            max_h = (ih - anchor_y) if sy > 0 else anchor_y
            nw = max(abs(mx - anchor_x), float(min_size))
            nh = max(abs(my - anchor_y), float(min_size))
            if nw / nh > aspect:
                nh = nw / aspect
            else:
                nw = nh * aspect
            if max_w > 0 and nw > max_w:
                nh *= max_w / nw
                nw = max_w
            if max_h > 0 and nh > max_h:
                nw *= max_h / nh
                nh = max_h
            nw_even = min(_even(nw, min_size), _max_even(max_w, min_size))
            nh_even = min(_even(nh, min_size), _max_even(max_h, min_size))
            if nw_even > 0 and nh_even > 0:
                if nw_even / nh_even > aspect * 1.02:
                    nh_even = min(
                        _even(nw_even / aspect, min_size),
                        _max_even(max_h, min_size),
                    )
                elif nw_even / nh_even < aspect / 1.02:
                    nw_even = min(
                        _even(nh_even * aspect, min_size),
                        _max_even(max_w, min_size),
                    )
            nx = anchor_x if sx > 0 else anchor_x - nw_even
            ny = anchor_y if sy > 0 else anchor_y - nh_even
            return normalize_crop(nx, ny, nw_even, nh_even, iw, ih, min_size=min_size)

        if sx:
            anchor_x = float(left if sx > 0 else right)
            cy = (top + bottom) / 2.0
            max_w = (iw - anchor_x) if sx > 0 else anchor_x
            max_h = 2.0 * min(cy, ih - cy)
            nw = max(abs(mx - anchor_x), float(min_size))
            nh = nw / aspect
            if max_h > 0 and nh > max_h:
                nh = max_h
                nw = nh * aspect
            if max_w > 0 and nw > max_w:
                nw = max_w
                nh = nw / aspect
            nw_even = min(_even(nw, min_size), _max_even(max_w, min_size))
            nh_even = min(
                _even(nh, min_size),
                _max_even(max_h, min_size) if max_h >= min_size else _even(max_h, 2),
            )
            if nh_even > 0 and nw_even / nh_even > aspect * 1.02:
                nh_even = min(
                    _even(nw_even / aspect, min_size),
                    _max_even(max_h, min_size) if max_h >= min_size else _even(max_h, 2),
                )
            elif nh_even > 0 and nw_even / nh_even < aspect / 1.02:
                nw_even = min(
                    _even(nh_even * aspect, min_size),
                    _max_even(max_w, min_size),
                )
            nx = anchor_x if sx > 0 else anchor_x - nw_even
            ny = cy - nh_even / 2.0
            return normalize_crop(nx, ny, nw_even, nh_even, iw, ih, min_size=min_size)

        # Vertical edge (n/s)
        anchor_y = float(top if sy > 0 else bottom)
        cx = (left + right) / 2.0
        max_h = (ih - anchor_y) if sy > 0 else anchor_y
        max_w = 2.0 * min(cx, iw - cx)
        nh = max(abs(my - anchor_y), float(min_size))
        nw = nh * aspect
        if max_w > 0 and nw > max_w:
            nw = max_w
            nh = nw / aspect
        if max_h > 0 and nh > max_h:
            nh = max_h
            nw = nh * aspect
        nh_even = min(_even(nh, min_size), _max_even(max_h, min_size))
        nw_even = min(
            _even(nw, min_size),
            _max_even(max_w, min_size) if max_w >= min_size else _even(max_w, 2),
        )
        if nw_even > 0 and nw_even / nh_even > aspect * 1.02:
            nh_even = min(
                _even(nw_even / aspect, min_size),
                _max_even(max_h, min_size),
            )
        elif nh_even > 0 and nw_even / nh_even < aspect / 1.02:
            nw_even = min(
                _even(nh_even * aspect, min_size),
                _max_even(max_w, min_size) if max_w >= min_size else _even(max_w, 2),
            )
        nx = cx - nw_even / 2.0
        ny = anchor_y if sy > 0 else anchor_y - nh_even
        return normalize_crop(nx, ny, nw_even, nh_even, iw, ih, min_size=min_size)

    # Free resize
    if "w" in handle:
        left = min(max(mx, 0.0), right - min_size)
    if "e" in handle:
        right = max(min(mx, float(iw)), left + min_size)
    if "n" in handle:
        top = min(max(my, 0.0), bottom - min_size)
    if "s" in handle:
        bottom = max(min(my, float(ih)), top + min_size)
    return normalize_crop(left, top, right - left, bottom - top, iw, ih, min_size=min_size)


def crop_filter_string(rect: tuple[int, int, int, int]) -> str:
    x, y, w, h = (int(v) for v in rect)
    return f"crop={w}:{h}:{x}:{y}"
