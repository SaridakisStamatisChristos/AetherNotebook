"""Inert rendering of notebook data. No network resolution, external TeX or trust flags."""
import base64
import html
import io
import re
import threading
from urllib.parse import urlsplit
from markdown_it import MarkdownIt
from PIL import Image,UnidentifiedImageError
from .canonical import ContractError,canonical
from .limits import Limits

_RENDER_LOCK=threading.RLock()

def esc(value):
    return html.escape(str(value),quote=True)

def text_block(value,cls="code"):
    return '<pre class="'+esc(cls)+'">'+esc(value)+'</pre>'

def validated_image(value,mime,*,limits=Limits()):
    """Decode bounded PNG/JPEG and re-encode clean PNG; never trust supplied MIME."""
    if mime not in ("image/png","image/jpeg") or type(value) is not str:
        raise ContractError("unsupported raster image")
    if len(value)>4*((limits.output_bytes+2)//3):
        raise ContractError("image byte budget exceeded")
    try:
        raw=base64.b64decode(value,validate=True)
        if len(raw)>limits.output_bytes: raise ContractError("image byte budget exceeded")
        with Image.open(io.BytesIO(raw)) as im:
            if im.format!={"image/png":"PNG","image/jpeg":"JPEG"}[mime]:
                raise ContractError("image format mismatch")
            if im.width*im.height>limits.image_pixels or max(im.width,im.height)>8192:
                raise ContractError("image pixel budget exceeded")
            if getattr(im,"n_frames",1)!=1: raise ContractError("animated image unsupported")
            im.verify()
        with Image.open(io.BytesIO(raw)) as im:
            im.load()
            out=io.BytesIO()
            clean=Image.new("RGBA",im.size)
            clean.paste(im.convert("RGBA"))
            clean.save(out,format="PNG")
            if out.tell()>limits.output_bytes: raise ContractError("rendered image exceeds budget")
            return base64.b64encode(out.getvalue()).decode("ascii")
    except (ValueError,OSError,SyntaxError,Image.DecompressionBombError) as exc:
        raise ContractError("invalid or oversized raster image") from exc

def _math_image(formula,env):
    # Local MathText subset, not arbitrary LaTeX. Limit complexity and count.
    count=env.get("math_count",0)+1; env["math_count"]=count
    if len(formula)>512 or count>32 or formula.count("{")>64:
        return '<code class="math-fallback">'+esc(formula)+'</code>'
    try:
        from matplotlib.mathtext import math_to_image
        from matplotlib import rc_context
        buffer=io.BytesIO()
        with _RENDER_LOCK,rc_context({"text.usetex":False,"mathtext.fontset":"dejavusans"}):
            math_to_image("$"+formula+"$",buffer,dpi=120,format="png",color="#26364a")
        data=validated_image(base64.b64encode(buffer.getvalue()).decode(),"image/png",limits=env["limits"])
        return '<img class="math" alt="'+esc(formula)+'" title="'+esc(formula)+'" src="data:image/png;base64,'+data+'">'
    except Exception:
        return '<code class="math-fallback" title="Unsupported local math syntax">'+esc(formula)+'</code>'

def _math_inline(state,silent):
    start=state.pos; src=state.src
    if src[start:start+1]!="$": return False
    delim="$$" if src[start:start+2]=="$$" else "$"
    end=src.find(delim,start+len(delim),min(len(src),start+520))
    if end<0 or end==start+len(delim): return False
    formula=src[start+len(delim):end]
    if "\n" in formula and delim=="$": return False
    if not silent:
        token=state.push("aether_math","",0); token.content=formula
    state.pos=end+len(delim)
    return True

def _image(tokens,idx,options,env):
    tok=tokens[idx]; src=tok.attrGet("src") or ""; alt=tok.content
    if src.startswith("attachment:"):
        bundle=env["attachments"].get(src[len("attachment:"):],{})
        for mime in ("image/png","image/jpeg"):
            if mime in bundle:
                try:
                    data=validated_image(bundle[mime],mime,limits=env["limits"])
                    return '<img class="attachment" alt="'+esc(alt)+'" src="data:image/png;base64,'+data+'">'
                except ContractError: break
    return '<span class="inert-image">[Image unavailable or blocked: '+esc(alt)+']</span>'

def _link_open(tokens,idx,options,env):
    href=tokens[idx].attrGet("href") or ""
    # No automatic fetch, relative file traversal, browser scripts, or local resource navigation.
    try:
        p=urlsplit(href)
        allowed=p.scheme.lower() in ("https","http","mailto") and not any(ord(c)<32 for c in href)
    except ValueError: allowed=False
    if allowed:
        return '<a href="'+esc(href)+'" rel="noopener noreferrer" target="_blank">'
    return '<a class="inert-link" aria-disabled="true">'

def markdown(source,attachments=None,*,limits=Limits()):
    if type(source) is not str or len(source.encode("utf-8"))>limits.source_bytes:
        raise ContractError("Markdown source budget exceeded")
    md=MarkdownIt("commonmark",{"html":False,"linkify":False,"maxNesting":20}).enable("table")
    md.inline.ruler.before("escape","aether_math",_math_inline)
    md.renderer.rules["aether_math"]=lambda tokens,idx,options,env:_math_image(tokens[idx].content,env)
    md.renderer.rules["image"]=_image
    md.renderer.rules["link_open"]=_link_open
    return md.render(source,{"attachments":attachments or {},"limits":limits})

def render_cell(cell,*,limits=Limits()):
    if cell.kind=="markdown": return markdown(cell.source,cell.attachments,limits=limits)
    return text_block(cell.source,"source "+cell.kind)
