"""Bounded deterministic output projection; raw events are separate immutable evidence."""
from copy import deepcopy
from .canonical import canonical, ContractError
from .limits import Limits
from .notebook_io import _mime

class OutputReducer:
    def __init__(self,epoch,*,limits=Limits()):
        self.epoch=epoch
        self.limits=limits
        self._cells={}
        self._sizes={}
        self._targets={}
        self._pending=set()
        self._bytes=0
        self.omitted=0
        self.orphans=0
        self.malformed=0

    def begin(self,cell_id):
        if cell_id not in self._cells and len(self._cells)>=self.limits.cells:
            raise ContractError("session output cell limit exceeded; restart or clear deleted cells")
        self.clear(cell_id)
        self._cells[cell_id]=[]
        self._sizes[cell_id]=[]

    def clear(self,cell_id):
        self._pending.discard(cell_id)
        self._bytes-=sum(self._sizes.pop(cell_id,[]))
        self._cells.pop(cell_id,None)
        for key in list(self._targets):
            self._targets[key]={t for t in self._targets[key] if t[0]!=cell_id}
            if not self._targets[key]: del self._targets[key]

    def outputs(self,cell_id):
        return deepcopy(self._cells.get(cell_id,[]))

    @property
    def retained_bytes(self): return self._bytes

    def _size(self,out):
        return len(canonical(out,self.limits))+1

    def _display_id(self,c):
        transient=c.get("transient",{})
        if type(transient) is not dict:
            raise ContractError("invalid display transient")
        display=transient.get("display_id")
        if display is not None and (type(display) is not str or not display or len(display)>256):
            raise ContractError("invalid display ID")
        return display

    def _convert(self,typ,c):
        if typ=="stream":
            if c.get("name") not in ("stdout","stderr") or type(c.get("text")) is not str:
                raise ContractError("invalid stream")
            return {"output_type":"stream","name":c["name"],"text":c["text"]}
        if typ=="error":
            if type(c.get("ename")) is not str or type(c.get("evalue")) is not str or type(c.get("traceback")) is not list or any(type(x) is not str for x in c["traceback"]):
                raise ContractError("invalid error output")
            return {"output_type":"error","ename":c["ename"],"evalue":c["evalue"],"traceback":c["traceback"]}
        if typ in ("display_data","execute_result","update_display_data"):
            if type(c.get("metadata",{})) is not dict:
                raise ContractError("invalid display metadata")
            out={"output_type":"display_data" if typ=="update_display_data" else typ,
                 "data":_mime(c.get("data"),self.limits),"metadata":c.get("metadata",{})}
            if typ=="execute_result":
                count=c.get("execution_count")
                if type(count) is not int or count<0: raise ContractError("invalid execution count")
                out["execution_count"]=count
            return out
        raise ContractError("unsupported event")

    def apply(self,cell_id,event,epoch):
        if epoch!=self.epoch:
            self.orphans+=1
            return
        if cell_id not in self._cells:
            self.begin(cell_id)
        try:
            typ,c=event["type"],event["content"]
            if type(c) is not dict:
                raise ContractError("invalid event content")
            if typ=="clear_output":
                if type(c.get("wait")) is not bool: raise ContractError("invalid clear wait")
                if c["wait"]: self._pending.add(cell_id)
                else: self.begin(cell_id)
                return
            out=self._convert(typ,c)
            display=self._display_id(c) if typ in ("display_data","execute_result","update_display_data") else None
            if cell_id in self._pending:
                self.begin(cell_id)
            if typ=="update_display_data":
                targets=self._targets.get(display,set())
                if not targets:
                    self.orphans+=1
                    return
                changes=[]
                per_cell_delta={}
                delta=0
                for target,index in sorted(targets):
                    original=self._cells[target][index]
                    replacement={**original,"data":out["data"],"metadata":out["metadata"]}
                    size=self._size(replacement)
                    diff=size-self._sizes[target][index]
                    delta+=diff
                    per_cell_delta[target]=per_cell_delta.get(target,0)+diff
                    changes.append((target,index,replacement,size))
                if self._bytes+delta>self.limits.revision_output_bytes or any(sum(self._sizes[k])+v>self.limits.output_bytes for k,v in per_cell_delta.items()):
                    self.omitted+=1
                    return
                for target,index,replacement,size in changes:
                    self._cells[target][index]=deepcopy(replacement)
                    self._sizes[target][index]=size
                self._bytes+=delta
                return
            size=self._size(out)
            if (size>self.limits.output_bytes or self._bytes+size>self.limits.revision_output_bytes
                or sum(self._sizes[cell_id])+size>self.limits.output_bytes
                or len(self._cells[cell_id])>=self.limits.output_events):
                self.omitted+=1
                return
            index=len(self._cells[cell_id])
            self._cells[cell_id].append(deepcopy(out))
            self._sizes[cell_id].append(size)
            self._bytes+=size
            if display:
                self._targets.setdefault(display,set()).add((cell_id,index))
        except (ContractError,KeyError,TypeError,ValueError):
            self.malformed+=1
            self.omitted+=1
