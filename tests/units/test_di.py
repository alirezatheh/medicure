import inject

from medicure.application.ports import MkvMergePort, TmdbPort
from medicure.di import DIContainer
from medicure.domain.services import MediaDomainService


class _DummyMkvMerge:
    def run(self, argv: list[str]) -> None:
        return None


def test_di_container_configure_reset_and_override() -> None:
    """Verify default bindings, idempotent configure, reset, and overrides."""
    assert DIContainer.is_configured() is False

    DIContainer.configure()
    assert DIContainer.is_configured() is True
    assert isinstance(inject.instance(MediaDomainService), MediaDomainService)
    assert inject.instance(TmdbPort) is not None

    DIContainer.configure()
    assert DIContainer.is_configured() is True

    dummy = _DummyMkvMerge()
    DIContainer.configure(
        lambda binder: binder.bind(MkvMergePort, dummy),
        clear=True,
    )
    assert inject.instance(MkvMergePort) is dummy

    DIContainer.reset()
    assert DIContainer.is_configured() is False
