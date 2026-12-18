"""Find an unambiguous DocumentsUI name using current screen geometry."""
import unicodedata

from native_vision import region_labels, region_ocr, locate_cell_label


def filename(text):
    # In a file picker punctuation, spelling and case can distinguish actual files.
    return unicodedata.normalize("NFC", str(text)).strip()


def heading_matches(jpg, name, *, roi=(0, 0, 1, .06), lang="eng"):
    """A caller with breadcrumb bounds can supply the actual normalized header."""
    expected = filename(name)
    if not expected:
        return False
    labels = region_labels(jpg, roi, lang=lang)
    if any(filename(t) == expected for t, _, _ in labels):
        return True
    return filename(region_ocr(jpg, roi, lang=lang)[0]) == expected


def locate_entry(jpg, name, *, roi=(0, 0, 1, 1), lang="eng", cells=(), frame=None):
    """Return normalized coordinates only. Reobserve the destination after navigation.

    Prefer exact accessible labels inside a clickable row or tile. A caller may
    also supply the current visible cell rectangles for per-cell OCR, including
    partially visible final rows. Never guess a row from a prior screen.
    """
    expected = filename(name)
    if not expected:
        return None
    if frame is not None:
        g = frame.get("geometry", {})
        if (not frame.get("snapshot") or frame.get("truncated") or frame.get("sensitive_fields_omitted")
                or not g.get("window_bounds_verified")):
            return None
        w, h = g["display_size"]
        hits = set()
        for n in frame["nodes"]:
            if n.get("editable") or not n.get("enabled", True):
                continue
            if not any(n.get(key+"_complete", True) and filename(n.get(key, "")) == expected
                       for key in ("text", "description")):
                continue
            l, t, r, b = n["bounds"]
            if not (0 <= l < r <= w and 0 <= t < b <= h):
                continue
            x, y = (l+r)/(2*w), (t+b)/(2*h)
            if not (roi[0] <= x <= roi[2] and roi[1] <= y <= roi[3]):
                continue
            for control in frame["nodes"]:
                if not control.get("clickable") or not control.get("enabled", True):
                    continue
                left, top, right, bottom = control["bounds"]
                if left <= l and top <= t and right >= r and bottom >= b:
                    hits.add((x, y))
        if hits:
            return next(iter(hits)) if len(hits) == 1 else None
    if cells:
        return locate_cell_label(jpg, name, cells, normalizer=filename, lang=lang)
    hits = [(x, y) for t, x, y in region_labels(jpg, roi, lang=lang) if filename(t) == expected]
    return hits[0] if len(hits) == 1 else None
