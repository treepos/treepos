from typing import Annotated, Any

import pytest
from pydantic import WithJsonSchema

from treepos.catalogue import CATALOGUE
from treepos.framework.catalogue import Catalogue
from treepos.framework.errors import DefinitionError
from treepos.framework.holds import Held, Holds
from treepos.framework.kind import Kind, Role, Version
from treepos.framework.many import Many
from treepos.framework.schemas import ANY_POLICY, ANY_REF, DRAFT, generate
from treepos.framework.spec import Spec

AUTHORING = generate(CATALOGUE, "github_com")


def schema(path: str) -> dict[str, Any]:
    return AUTHORING[path]


def spec(path: str) -> dict[str, Any]:
    return schema(path)["properties"]["spec"]


def is_ref(name: str) -> bool:
    return CATALOGUE.role(name) is Role.REF or any(
        CATALOGUE.role(each) is Role.REF for each in CATALOGUE.implementations(name)
    )


def test_every_line_has_an_authoring_schema_and_but_for_a_ref_a_resolved_one() -> None:
    for name in CATALOGUE.kinds:
        for line in CATALOGUE.lines(name):
            assert f"github_com/{name}/{line}.json" in AUTHORING
            resolved = f"github_com/{name}/{line}.resolved.json"
            assert (resolved in AUTHORING) is not is_ref(name), resolved
    assert {"ref", "ref/file", "ref/repo"} <= {name for name in CATALOGUE.kinds if is_ref(name)}


def test_a_schema_says_it_is_generated_and_from_what() -> None:
    assert "generated" in schema("github_com/team/0.1.json")["$comment"].lower()


def test_a_schema_names_its_draft_but_no_home_so_its_links_follow_where_it_was_read() -> None:
    team = schema("github_com/team/0.1.json")
    assert team["$schema"] == DRAFT
    assert "$id" not in team


def test_the_envelope_fixes_the_kind_and_takes_any_patch_of_the_line() -> None:
    envelope = schema("github_com/team/0.1.json")["properties"]
    assert envelope["kind"] == {"const": "team"}
    assert envelope["version"] == {"type": "string", "pattern": r"^0\.1\.(0|[1-9][0-9]*)$"}


def test_a_held_field_takes_the_lines_its_version_accepts_or_a_ref_or_a_policy() -> None:
    teams = spec("github_com/repository_config/0.1.json")["properties"]["teams"]
    assert teams["items"] == {
        "anyOf": [
            {"$ref": "../team/0.1.json"},
            {"$ref": f"../{ANY_REF}.json"},
            {"$ref": f"../{ANY_POLICY}.json"},
        ]
    }


def test_a_resolved_schema_takes_a_policy_but_never_a_ref() -> None:
    teams = AUTHORING["github_com/repository_config/0.1.resolved.json"]["properties"]["spec"]
    assert teams["properties"]["teams"]["items"] == {
        "anyOf": [{"$ref": "../team/0.1.resolved.json"}, {"$ref": f"../{ANY_POLICY}.resolved.json"}]
    }


def test_a_refs_own_fields_never_take_a_ref() -> None:
    renderer = spec("github_com/ref/file/0.1.json")["properties"]["renderer"]
    assert renderer["anyOf"][0]["anyOf"] == [
        {"$ref": "../../renderer/0.1.json"},
        {"$ref": f"../../{ANY_POLICY}.json"},
    ]


def test_a_held_contract_points_at_the_contract_lines_schema() -> None:
    members = spec("github_com/team/0.1.json")["properties"]["github"]["properties"]["members"]
    assert {"$ref": "../member_source/0.1.json"} in members["anyOf"]


def test_a_contract_lines_schema_is_any_implementation_of_it() -> None:
    contract = schema("github_com/revision/0.1.json")
    assert contract["anyOf"] == [
        {"$ref": "branch/0.1.json"},
        {"$ref": "commit/0.1.json"},
    ]


def test_any_ref_and_any_policy_list_every_line_the_engine_supports() -> None:
    # anyOf, not oneOf: an alternative added later never makes a file that matched fail
    assert schema(f"github_com/{ANY_REF}.json")["anyOf"] == [{"$ref": "ref/0.1.json"}]
    assert schema(f"github_com/{ANY_POLICY}.json")["anyOf"] == [{"$ref": "policy/0.1.json"}]


def test_a_lists_size_limit_counts_items() -> None:
    topics = spec("github_com/repository_config/0.1.json")["properties"]["github"]
    topics = topics["properties"]["topics"]
    assert topics["maxItems"] == 20
    assert "maxLength" not in topics


class Gadget(Spec):
    name: str


class Shelf(Spec):
    gadgets: Annotated[Many[Held], Holds("gadget")] = ()


def test_a_holder_accepting_a_line_after_1_0_is_refused_until_its_schema_can_grow() -> None:
    gadget = Kind(
        name="gadget",
        role=Role.OBJECT,
        model=Gadget,
        versions=(Version[Gadget, Gadget](line="1.0", spec=Gadget),),
    )
    shelf = Kind(
        name="shelf",
        role=Role.OBJECT,
        model=Shelf,
        versions=(
            Version[Shelf, Shelf](
                line="0.1", spec=Shelf, accepts={"gadgets": {"gadget": ("1.0",)}}
            ),
        ),
    )
    with pytest.raises(DefinitionError, match=r"shelf 0\.1: gadgets accepts gadget 1\.0"):
        generate(Catalogue.build([shelf, gadget]), "github_com")


class Loose(Spec):
    gadgets: Annotated[Held, Holds("gadget"), WithJsonSchema({"type": "object"})]


def test_a_held_field_whose_schema_has_no_place_for_what_it_holds_is_refused() -> None:
    gadget = Kind(
        name="gadget",
        role=Role.OBJECT,
        model=Gadget,
        versions=(Version[Gadget, Gadget](line="0.1", spec=Gadget),),
    )
    loose = Kind(
        name="loose",
        role=Role.OBJECT,
        model=Loose,
        versions=(
            Version[Loose, Loose](
                line="0.1", spec=Loose, accepts={"gadgets": {"gadget": ("0.1",)}}
            ),
        ),
    )
    with pytest.raises(DefinitionError, match=r"loose 0\.1: gadgets has no place"):
        generate(Catalogue.build([loose, gadget]), "github_com")
