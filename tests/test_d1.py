import base64,io
from PIL import Image
from aethernotebook.render import markdown,render_cell
from aethernotebook.contracts import Cell
from aethernotebook.limits import Limits

def test_local_markdown_math_unicode_and_raw():
    s=markdown("# Δ\n\n- outer\n  - inner\n\n| A | B |\n|---|---|\n| 1 | 2 |\n\n$E=mc^2$\n\n~~~python\nx=2\n~~~")
    assert "<h1>Δ</h1>" in s and "<table>" in s and "<ul>" in s
    assert 'class="math"' in s and 'alt="E=mc^2"' in s and "data:image/png;base64," in s
    assert "math-fallback" in markdown(r"$\notARealCommand{bad}$")
    assert "&lt;script&gt;" in render_cell(Cell("x","raw","<script>alert(1)</script>"))

def test_untrusted_markup_and_images_inert():
    s=markdown('<script>window.pwned=1</script>\n\n<img src="https://bad.invalid/pixel" onerror="alert(1)">\n\n![remote](https://bad.invalid/pixel)\n\n[bad](javascript:alert(1))\n\n[web](https://example.com)')
    assert "<script>" not in s and '<img src="https:' not in s
    assert "inert-image" in s and 'href="javascript:' not in s
    assert 'rel="noopener noreferrer"' in s
    b=io.BytesIO(); Image.new("RGB",(2,2)).save(b,format="PNG")
    payload=base64.b64encode(b.getvalue()).decode()
    assert 'src="data:image/png;base64,' in markdown("![local](attachment:tiny.png)",{"tiny.png":{"image/png":payload}})
    assert "inert-image" in markdown("![local](attachment:tiny.png)",{"tiny.png":{"image/svg+xml":"<svg onload='alert(1)'/>"}})
    assert "inert-image" in markdown("![local](attachment:tiny.png)",{"tiny.png":{"image/png":payload}},limits=Limits(image_pixels=1))


def test_corrupt_png_checksum_is_inert():
    import pytest
    from aethernotebook.canonical import ContractError
    from aethernotebook.render import validated_image
    broken="iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAQAAAC1HAwCAAAAC0lEQVR42mP8/x8AAwMCAO+jN1sAAAAASUVORK5CYII="
    with pytest.raises(ContractError):
        validated_image(broken,"image/png")
    rendered=markdown("![broken](attachment:bad.png)",{"bad.png":{"image/png":broken}})
    assert "inert-image" in rendered and "<img" not in rendered
