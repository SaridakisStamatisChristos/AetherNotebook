import base64,io
import pytest
from PIL import Image
from aethernotebook.rich_output import render_output,static_svg
from aethernotebook.render import validated_image
from aethernotebook.canonical import ContractError
from aethernotebook.limits import Limits

def rich(data):return {"output_type":"display_data","data":data,"metadata":{"trusted":True}}

def test_rich_table_and_mime_inert():
    out=rich({"application/json":{"columns":["x","value"],"rows":[[1,2.5],[2,"<script>"]]},"text/html":"<img src=x onerror=alert(1)>","application/javascript":"window.bad=1","text/plain":"fallback"})
    h=render_output(out)
    assert "<table>" in h and "<td>2.5</td>" in h and "&lt;script&gt;" in h
    assert "window.bad=1" not in h and "onerror=alert" not in h and "Inert MIME retained" in h
    assert "fallback" in h
    assert "invalid JSON" in render_output(rich({"application/json":float("nan")}))
    assert "&lt;script&gt;" in render_output({"output_type":"stream","name":"stdout","text":"<script>"})
    assert "ValueError" in render_output({"output_type":"error","ename":"ValueError","evalue":"<x>","traceback":["<script>"]})

def test_raster_validation_and_static_svg():
    b=io.BytesIO();Image.new("RGB",(4,3)).save(b,format="PNG")
    data=base64.b64encode(b.getvalue()).decode()
    assert "Download safe image" in render_output(rich({"image/png":data}))
    assert "Blocked" in render_output(rich({"image/png":"not-base64"}))
    assert "Blocked" in render_output(rich({"image/png":data}),limits=Limits(image_pixels=4))
    with pytest.raises(ContractError):validated_image(data,"image/jpeg")
    svg='<svg xmlns="http://www.w3.org/2000/svg" width="100" height="100"><path d="M 0 0 L 50 50" stroke="red"/></svg>'
    assert "<path" in base64.b64decode(static_svg(svg)).decode()
    for bad in ['<svg onload="alert(1)"/>','<svg><script>alert(1)</script></svg>','<svg><image href="https://bad.invalid"/></svg>','<!DOCTYPE svg><svg/>','<svg><path fill="url(https://bad.invalid)"/></svg>','<svg width="1000000"/>']:
        with pytest.raises(ContractError):static_svg(bad)
