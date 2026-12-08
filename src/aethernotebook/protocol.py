"""Correlate a single request's shell reply and IOPub idle, never idle alone."""
from dataclasses import dataclass
from .canonical import canonical, strict_loads, ContractError
from .limits import Limits

class ProtocolError(ContractError):
    pass

_OUTPUT = {"stream","execute_result","display_data","error","clear_output","update_display_data"}
class Correlation:
    def __init__(self,msg_id,epoch,*,limits=Limits()):
        self.msg_id=msg_id
        self.epoch=epoch
        self.limits=limits
        self.idle=False
        self.busy=False
        self.shell=None
        self.events=[]
        self.retained_bytes=0
        self.orphans=0
        self.omitted=0
        self.unsupported=0
        self.protocol_error=None
        self.output_error=False
    def accept(self,channel,message,epoch):
        if epoch!=self.epoch or message.get("parent_header",{}).get("msg_id")!=self.msg_id:
            self.orphans+=1
            return
        typ=message.get("msg_type",message.get("header",{}).get("msg_type"))
        content=message.get("content")
        if type(content) is not dict:
            self.protocol_error="malformed message content"
            return
        if channel=="shell":
            if typ!="execute_reply":
                self.unsupported+=1
                return
            if self.shell is not None:
                self.protocol_error="duplicate shell reply"
                return
            if content.get("status") not in ("ok","error","abort"):
                self.protocol_error="invalid execute_reply status"
                return
            self.shell=dict(content)
        elif channel=="iopub":
            if typ=="status":
                state=content.get("execution_state")
                if state=="busy": self.busy=True
                elif state=="idle": self.idle=True
                return
            if typ in _OUTPUT:
                if typ=="error": self.output_error=True
                try:
                    event=canonical({"type":typ,"content":content},self.limits)
                except ContractError:
                    self.omitted+=1
                    return
                if len(self.events)>=self.limits.output_events or self.retained_bytes+len(event)>self.limits.output_bytes:
                    self.omitted+=1
                    return
                self.events.append(event)
                self.retained_bytes+=len(event)
            elif typ!="execute_input":
                self.unsupported+=1
        else:
            self.unsupported+=1
    @property
    def complete(self):
        return self.shell is not None and self.idle
    @property
    def state(self):
        if self.protocol_error:
            return "protocol_error"
        if not self.complete:
            return "running"
        if self.shell["status"]=="ok" and not self.output_error:
            return "succeeded"
        return "error"
    def basic_outputs(self):
        result=[]
        for raw in self.events:
            event=strict_loads(raw,self.limits)
            typ,content=event["type"],event["content"]
            if typ=="stream":
                result.append({"output_type":"stream","name":content.get("name"),"text":content.get("text")})
            elif typ in ("display_data","execute_result"):
                out={"output_type":typ,"data":content.get("data",{}),"metadata":content.get("metadata",{})}
                if typ=="execute_result": out["execution_count"]=content.get("execution_count")
                result.append(out)
            elif typ=="error":
                result.append({"output_type":"error",**{k:content.get(k) for k in ("ename","evalue","traceback")}})
        return result
