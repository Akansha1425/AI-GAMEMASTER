"""World loader validation tests."""

from __future__ import annotations

import copy

import pytest
import yaml

from app.core.world_loader import WorldConfigError, load_world
from conftest import ROOT


def test_valid_world_loads(world):
    assert len(world.rooms) == 8
    assert len(world.items) == 12
    assert len(world.doors) == 2
    assert len(world.npcs) == 1
    assert world.starting["room"] == "cellar"
    assert world.win["room"] == "lantern_room"
    assert world.buyback_price("tower_key") == 2
    assert world.buyback_price("rusted_hinge") == 0


def test_door_exits_are_reciprocal(world):
    for door in world.doors.values():
        refs = [
            (room_id, direction, exit_def.to)
            for room_id, room in world.rooms.items()
            for direction, exit_def in room.exits.items()
            if exit_def.door == door.id
        ]
        assert len(refs) == 2
        assert refs[0][0] == refs[1][2]
        assert refs[1][0] == refs[0][2]


@pytest.mark.parametrize(
    "mutate, expected",
    [
        (lambda cfg: cfg["rooms"].pop("garden"), "exactly 8 rooms"),
        (lambda cfg: cfg["items"].pop("oil_lamp"), "exactly 12 items"),
        (lambda cfg: cfg["rooms"]["cellar"]["exits"]["up"].update(to="nowhere"), "unknown room"),
        (lambda cfg: cfg["doors"].pop("door_lantern"), "exactly 2 locked doors"),
        (lambda cfg: cfg["doors"]["door_tower"].update(key_item="ghost_key"), "unknown item"),
        (lambda cfg: cfg["npcs"].clear(), "exactly 1 shopkeeper"),
        (lambda cfg: cfg["starting"].update(coins=-1), "cannot be negative"),
        (lambda cfg: cfg["win"]["requires"].update(flag="ghost"), "unknown flag"),
        (lambda cfg: cfg["pricing"].update(rounding="bankers"), "rounding"),
    ],
)
def test_invalid_configurations_are_rejected(tmp_path, mutate, expected):
    raw = yaml.safe_load((ROOT / "world.yaml").read_text(encoding="utf-8"))
    mutate(raw)
    bad_path = tmp_path / "bad.yaml"
    bad_path.write_text(yaml.safe_dump(raw), encoding="utf-8")
    with pytest.raises(WorldConfigError) as exc:
        load_world(bad_path)
    assert expected.lower() in str(exc.value).lower()


def test_missing_file_is_rejected(tmp_path):
    with pytest.raises(WorldConfigError, match="world file not found"):
        load_world(tmp_path / "missing.yaml")


def test_non_portable_item_cannot_be_consumable(tmp_path):
    raw = yaml.safe_load((ROOT / "world.yaml").read_text(encoding="utf-8"))
    raw["items"]["brass_bell"]["consumable"] = True
    bad_path = tmp_path / "bad.yaml"
    bad_path.write_text(yaml.safe_dump(raw), encoding="utf-8")
    with pytest.raises(WorldConfigError, match="portable"):
        load_world(bad_path)


def test_interaction_flags_must_be_declared(tmp_path):
    raw = yaml.safe_load((ROOT / "world.yaml").read_text(encoding="utf-8"))
    raw["item_interactions"]["oil_lamp"]["sets_flags"] = {"ghost_flag": True}
    bad_path = tmp_path / "bad.yaml"
    bad_path.write_text(yaml.safe_dump(raw), encoding="utf-8")
    with pytest.raises(WorldConfigError, match="unknown flag"):
        load_world(bad_path)


def test_safe_yaml_loader_does_not_execute_tags(tmp_path):
    payload = copy.deepcopy("version: 1\n")
    bad_path = tmp_path / "unsafe.yaml"
    bad_path.write_text(
        "!!python/object/apply:os.system ['echo unsafe']\n" + payload, encoding="utf-8"
    )
    with pytest.raises(WorldConfigError):
        load_world(bad_path)
