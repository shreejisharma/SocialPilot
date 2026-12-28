import io

from PIL import Image, ImageChops

from app.ai import poster


def _photo():
    b = io.BytesIO()
    Image.new("RGB", (300, 300), (180, 90, 40)).save(b, "JPEG")
    return b.getvalue()


def _speakers(n):
    return [{"name": f"Speaker {i}", "designation": "Director", "company": "ACME Corp"} for i in range(n)]


def test_header_and_footer_fixed_for_any_content():
    a = poster.render_poster(poster.default_layout("Short", "1 Jan", "10 AM", "Hall", []), [])
    lay = poster.default_layout("A very long event title " * 4, "31 December 2027", "5 PM", "Far away venue",
                                _speakers(3))
    b = poster.render_poster(lay, [_photo()] * 3)
    assert a.size == b.size == (poster.W, poster.H)
    assert ImageChops.difference(a.crop((0, 0, poster.W, poster.HEADER_H)),
                                 b.crop((0, 0, poster.W, poster.HEADER_H))).getbbox() is None
    assert ImageChops.difference(a.crop((0, poster.H - poster.FOOTER_H, poster.W, poster.H)),
                                 b.crop((0, poster.H - poster.FOOTER_H, poster.W, poster.H))).getbbox() is None


def test_editor_overrides_change_output():
    lay = poster.default_layout("Title", "1 Jan", "10 AM", "Hall", _speakers(1))
    base = poster.render_poster(lay, [_photo()])
    lay["title"]["color"] = "#ff0000"
    lay["speakers"][0]["photo"]["y"] += 120
    assert ImageChops.difference(base, poster.render_poster(lay, [_photo()])).getbbox() is not None
