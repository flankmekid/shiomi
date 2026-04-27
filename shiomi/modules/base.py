from abc import ABC, abstractmethod
from dataclasses import dataclass, field
from typing import Literal

type Severity = Literal["high", "medium", "low", "info"]
type ModuleStatus = Literal["ok", "failed", "skipped"]


@dataclass
class Finding:
    severity: Severity
    title: str
    detail: str
    source: str
    entity_type: str | None = None
    entity_value: str | None = None


@dataclass
class ModuleResult:
    module: str
    status: ModuleStatus
    findings: list[Finding] = field(default_factory=list)
    error: str | None = None


class Module(ABC):
    name: str
    description: str
    accepts: list[str]
    timeout: int = 30

    @abstractmethod
    async def run(self, profile: dict) -> ModuleResult:
        ...

    async def cleanup(self) -> None:
        pass
