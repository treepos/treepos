"""`repository_config` 0.1: a repo's visibility and topics, read into the model with each provider
setting left as GitHub has it, and no provider setting of its own."""

from typing import Any

from tests.support.walk import built

from treepos.github.repository.provider import ProviderSettings
from treepos.kinds.repository_config.spec import RepositoryConfigSpec


def config(version: str, **github: Any) -> dict[str, Any]:
    return {
        "kind": "repository_config",
        "version": version,
        "handle": "api",
        "spec": {"github": github},
    }


def model(version: str, **github: Any) -> RepositoryConfigSpec:
    read, findings = built(config(version, **github))
    assert findings == []
    assert read is not None
    return read.placed.spec


def test_a_0_1_config_reads_as_written_leaving_each_provider_setting_unset() -> None:
    github = model("0.1.0", visibility="public", topics=["config"]).github
    assert (github.visibility, github.topics) == ("public", ("config",))
    assert ProviderSettings.model_validate(github.model_dump(exclude={"visibility", "topics"})) == (
        ProviderSettings()
    )


def test_a_provider_setting_in_a_0_1_config_is_refused_as_0_1_has_none() -> None:
    _, findings = built(config("0.1.0", has_wiki=False))
    assert findings == ["spec.github.has_wiki: isn't a field of repository_config 0.1"]
