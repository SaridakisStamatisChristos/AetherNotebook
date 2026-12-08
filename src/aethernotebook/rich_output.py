"""Deterministic inert scientific output presentation. Raw evidence stays unchanged."""
import base64
import json
import re
import xml.etree.ElementTree as ET
from .canonical import canonical,ContractError
from .limits import Limits
from .render import esc,text_block,validated_image

_SVG_NS="http://www.w3.org/2000/svg"
_TAGS={"svg","g","path","rect","circle","ellipse","line","polyline","polygon","text","title","desc"}
_NUMERIC={"x","y","x1","x2","y1","y2","cx","cy","r","rx","ry","width","height","stroke-width","opacity","fill-opacity","stroke-opacity","font-size","viewBox","points","d","transform"}
_PAINT={"fill","stroke"}
_TEXT={"font-family","text-anchor","stroke-linecap","stroke-linejoin","fill-rule"}
_SAFE_NUM=re.compile(r"^[0-9eE+.,\s\-MmLlHhVvCcSsQqTtAaZz()a-zA-Z]*$")
_SAFE_PAINT=re.compile(r"^(?:none|currentColor|#[0-9a-fA-F]{3,8}|[a-zA-Z]{1,24})$")
_SAFE_TEXT=re.compile(r"^[a-zA-Z0-9 ,_-]{1,80}$")

def static_svg(value,*,limits=Limits()):
    """Strict small static SVG subset, reconstructed rather than trusted raw markup."""
    if type(value) is not str or len(value.encode("utf-8"))>min(limits.output_bytes,262144):
        raise ContractError("SVG size exceeded")
    if "<!" in value or "<?" in value: raise ContractError("SVG declarations forbidden")
    try: root=ET.fromstring(value)
    except ET.ParseError as exc: raise ContractError("invalid SVG") from exc
    if root.tag not in ("svg","{"+_SVG_NS+"}svg"): raise ContractError("not SVG")
    count=0
    def rebuild(node,depth):
        nonlocal count
        count+=1
        if count>2000 or depth>24: raise ContractError("SVG complexity exceeded")
        tag=node.tag
        if tag.startswith("{"+_SVG_NS+"}"): tag=tag[len(_SVG_NS)+2:]
        if tag not in _TAGS: raise ContractError("unsupported SVG element")
        new=ET.Element(tag)
        for k,v in node.attrib.items():
            if len(v)>8192 or (k in _NUMERIC and not _SAFE_NUM.fullmatch(v)):
                raise ContractError("invalid SVG attribute")
            if k in _NUMERIC:
                if any(c in v.lower() for c in ("url","nan","inf")): raise ContractError("unsafe SVG numeric attribute")
            elif k in _PAINT:
                if not _SAFE_PAINT.fullmatch(v): raise ContractError("unsafe SVG paint")
            elif k in _TEXT:
                if not _SAFE_TEXT.fullmatch(v): raise ContractError("unsafe SVG text style")
            else: raise ContractError("unsupported SVG attribute")
            if k in ("width","height") and tag=="svg":
                try: n=float(v)
                except ValueError as exc: raise ContractError("invalid SVG dimensions") from exc
                if not 0<n<=4096: raise ContractError("SVG dimensions exceeded")
            new.set(k,v)
        if node.text and len(node.text)>4096: raise ContractError("SVG text exceeded")
        new.text=node.text
        for child in node: new.append(rebuild(child,depth+1))
        new.tail=node.tail
        return new
    safe=rebuild(root,0)
    safe.set("xmlns",_SVG_NS)
    safe.set("width",safe.get("width","640")); safe.set("height",safe.get("height","480"))
    if float(safe.get("width"))*float(safe.get("height"))>limits.image_pixels:
        raise ContractError("SVG pixel budget exceeded")
    return base64.b64encode(ET.tostring(safe,encoding="utf-8")).decode("ascii")

def _scalar(v):
    if type(v) is str:return v
    return json.dumps(v,ensure_ascii=False,allow_nan=False,separators=(",",":"))

def _table(value):
    if type(value) is dict and type(value.get("columns")) is list and type(value.get("rows")) is list:
        columns=value["columns"]; rows=value["rows"]
    elif type(value) is list and value and all(type(x) is dict for x in value):
        columns=list(value[0]); rows=[[x.get(k) for k in columns] for x in value]
    else:return ""
    if not columns or len(columns)>64 or len(rows)>1000 or any(type(r) is not list or len(r)!=len(columns) for r in rows):
        return ""
    return '<div class="table-scroll"><table><thead><tr>'+''.join("<th>"+esc(_scalar(c))+"</th>" for c in columns)+'</tr></thead><tbody>'+''.join("<tr>"+''.join("<td>"+esc(_scalar(x))+"</td>" for x in row)+"</tr>" for row in rows)+'</tbody></table></div>'

def _json(value,limits):
    if len(canonical(value,limits))>limits.output_bytes: raise ContractError("JSON output exceeds budget")
    raw=json.dumps(value,ensure_ascii=False,allow_nan=False,indent=2)
    if len(raw)>262144: raw=raw[:262144]+"\n[Presentation truncated; raw evidence retained]"
    return _table(value)+'<details open><summary>JSON data</summary>'+text_block(raw,"json")+'</details>'

def _image(data,mime,limits):
    if mime=="image/svg+xml": result=static_svg(data,limits=limits); target="image/svg+xml"; suffix="svg"
    else: result=validated_image(data,mime,limits=limits); target="image/png";suffix="png"
    uri="data:"+target+";base64,"+result
    return '<figure class="scientific-image"><img loading="lazy" alt="Scientific output" src="'+uri+'"><figcaption><a href="'+uri+'" download="scientific-output.'+suffix+'">Download safe image</a></figcaption></figure>'

def render_output(output,*,limits=Limits()):
    """Only output from this function is suitable for the static HTML surface."""
    typ=output.get("output_type")
    if typ=="stream": return text_block(output.get("text",""),"stream "+("stderr" if output.get("name")=="stderr" else "stdout"))
    if typ=="error":
        trace=output.get("traceback",[])
        if type(trace) is list and all(type(x) is str for x in trace): trace="\n".join(trace)
        return '<section class="error" role="note"><strong>'+esc(output.get("ename","Error"))+': '+esc(output.get("evalue",""))+'</strong>'+text_block(trace,"traceback")+'</section>'
    if typ not in ("display_data","execute_result"): return '<p>Unsupported output type; raw evidence retained.</p>'
    data=output.get("data",{})
    if type(data) is not dict:return '<p>Malformed output data.</p>'
    fragments=[]
    for mime in ("image/png","image/jpeg","image/svg+xml"):
        if mime in data:
            try: fragments.append(_image(data[mime],mime,limits));break
            except ContractError: fragments.append('<p>Blocked invalid or unsupported '+esc(mime)+'</p>')
    numeric="application/vnd.aethernotebook.numeric+json"
    for mime in ("application/json",numeric):
        if mime in data:
            try:fragments.append(_json(data[mime],limits))
            except (ContractError,ValueError,TypeError):fragments.append('<p>Blocked invalid JSON output.</p>')
    if "text/plain" in data:fragments.append(text_block(data["text/plain"],"result"))
    blocked=sorted(set(data)-{"image/png","image/jpeg","image/svg+xml","application/json",numeric,"text/plain"})
    if blocked: fragments.append('<p class="inert-mime">Inert MIME retained: '+esc(", ".join(blocked))+'</p>')
    return "".join(fragments) or '<p>No safely renderable MIME; raw evidence retained.</p>'

def render_outputs(outputs,*,limits=Limits()):
    result=[]; total=0
    for output in outputs:
        item=render_output(output,limits=limits)
        total+=len(item.encode("utf-8"))
        if total>limits.revision_output_bytes:
            result.append("<p>Presentation quota exceeded; raw evidence retained.</p>");break
        result.append(item)
    return "".join(result)
