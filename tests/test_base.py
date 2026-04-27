from shiomi.modules.base import Module, ModuleResult, Finding


def test_module_abstract():
    class ConcreteModule(Module):
        name = "concrete"
        description = "test"
        accepts = ["emails"]
        
        async def run(self, profile):
            return ModuleResult(
                module=self.name,
                status="ok",
                findings=[],
            )
    
    mod = ConcreteModule()
    assert mod.name == "concrete"
    assert mod.timeout == 30
    assert mod.accepts == ["emails"]

    class IncompleteModule(Module):
        name = "incomplete"
        description = "test"
        accepts = []
    
    try:
        IncompleteModule()
        assert False, "Should have raised TypeError"
    except TypeError:
        pass


def test_finding_dataclass():
    finding = Finding(
        severity="high",
        title="Test Breach",
        detail="Found in breach",
        source="HIBP",
    )
    assert finding.severity == "high"
    assert finding.title == "Test Breach"
    assert finding.source == "HIBP"


def test_module_result_dataclass():
    findings = [
        Finding(
            severity="high",
            title="Breach",
            detail="test",
            source="test",
        )
    ]
    result = ModuleResult(
        module="TestModule",
        status="ok",
        findings=findings,
    )
    assert result.module == "TestModule"
    assert result.status == "ok"
    assert len(result.findings) == 1
    assert result.error is None
    
    result_with_error = ModuleResult(
        module="TestModule",
        status="failed",
        findings=[],
        error="Something went wrong",
    )
    assert result_with_error.error == "Something went wrong"