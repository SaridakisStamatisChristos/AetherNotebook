"""Explicit ephemeral approval; never deserialize trust from notebook metadata."""
from dataclasses import dataclass
from .contracts import new_id
from .canonical import ContractError
from .environments import KernelEnvironment

@dataclass(frozen=True,slots=True)
class Approval:
    token: str
    revision_id: str
    source_digest: str
    environment: KernelEnvironment
    project_root: str
    mode: str

class ApprovalRegistry:
    def __init__(self): self._tokens={}
    def issue(self,revision,environment,root,mode,*,allow_code_execution=False):
        if allow_code_execution is not True:
            raise ContractError("explicit approval required: Python runs with local user permissions")
        if mode not in ("interactive","clean") or type(environment) is not KernelEnvironment:
            raise ContractError("invalid approval mode or environment")
        a=Approval(new_id(),revision.id,revision.source_digest,environment,str(root),mode)
        self._tokens[a.token]=a
        return a
    def validate(self,approval,revision,root,mode):
        if type(approval) is not Approval or self._tokens.get(approval.token) is not approval:
            raise ContractError("missing or unrecognized local execution approval")
        if (approval.revision_id!=revision.id or approval.source_digest!=revision.source_digest
            or approval.project_root!=str(root) or approval.mode!=mode):
            raise ContractError("approval does not match frozen source, root or execution mode")
        return approval.environment
