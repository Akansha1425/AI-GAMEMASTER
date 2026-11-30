"""Load and validate the complete game world from world.yaml.

No world facts live in Python business logic. A configuration error is fatal at
startup and includes the YAML path that caused it.
"""

from __future__ import annotations

import math
import re
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

import yaml


class WorldConfigError(ValueError):
    """Raised when world.yaml is missing, malformed or internally inconsistent."""


@dataclass(frozen=True)
class ExitDef:
    to: str
    door: str | None = None


@dataclass(frozen=True)
class RoomDef:
    id: str
    name: str
    description: str
    exits: dict[str, ExitDef]
    on_enter: dict[str, Any] | None = None


@dataclass(frozen=True)
class ItemDef:
    id: str
    name: str
    portable: bool
    consumable: bool
    location: str
    base_price: int
    aliases: tuple[str, ...]
    description: str
    look_text: str
    hidden_in: str | None = None


@dataclass(frozen=True)
class DoorDef:
    id: str
    name: str
    key_item: str
    consumes_key: bool
    locked_message: str
    unlock_message: str


@dataclass(frozen=True)
class NpcDef:
    id: str
    name: str
    aliases: tuple[str, ...]
    room: str
    personality: str
    greeting: str
    discount_policy: str
    stock: dict[str, int]
    stock_quantities: dict[str, int]


@dataclass(frozen=True)
class FeatureDef:
    """Room scenery that can be inspected but is not a portable world item."""

    id: str
    name: str
    room: str
    aliases: tuple[str, ...]
    look_text: str
    kind: str = "scenery"
    linked_door: str | None = None
    look_text_when_locked: str = ""
    look_text_when_unlocked: str = ""
    discovers_item: str | None = None
    discovery_flag: str | None = None
    discovery_message: str = ""
    discovered_look_text: str = ""


@dataclass(frozen=True)
class InteractionDef:
    item_id: str
    requires: dict[str, Any] = field(default_factory=dict)
    sets_flags: dict[str, bool] = field(default_factory=dict)
    health_delta: int = 0
    consume: bool = False
    message: str = ""
    repeat_message: str = ""


@dataclass(frozen=True)
class World:
    version: int
    title: str
    genre: str
    tagline: str
    flags: tuple[str, ...]
    pricing: dict[str, Any]
    starting: dict[str, Any]
    win: dict[str, Any]
    loss: dict[str, Any]
    rooms: dict[str, RoomDef]
    items: dict[str, ItemDef]
    doors: dict[str, DoorDef]
    npcs: dict[str, NpcDef]
    features: dict[str, FeatureDef]
    interactions: dict[str, InteractionDef]
    _alias_index: dict[str, tuple[str, ...]] = field(default_factory=dict, repr=False)
    _feature_alias_index: dict[str, tuple[str, ...]] = field(default_factory=dict, repr=False)
    _npc_alias_index: dict[str, tuple[str, ...]] = field(default_factory=dict, repr=False)

    @staticmethod
    def normalize_alias(value: str) -> str:
        return re.sub(r"[^a-z0-9]+", " ", value.lower()).strip()

    def initial_room_items(self) -> dict[str, list[str]]:
        result: dict[str, list[str]] = {room_id: [] for room_id in self.rooms}
        for item in self.items.values():
            if item.location != "stock":
                result[item.location].append(item.id)
        return result

    def initial_stock(self) -> dict[str, int]:
        """Starting stock quantities; prices live in NpcDef.stock."""
        return {
            item_id: quantity
            for npc in self.npcs.values()
            for item_id, quantity in npc.stock_quantities.items()
        }

    def stock_price(self, item_id: str) -> int:
        for npc in self.npcs.values():
            if item_id in npc.stock:
                return npc.stock[item_id]
        return self.items[item_id].base_price

    def configured_stock_quantity(self, item_id: str) -> int:
        return sum(npc.stock_quantities.get(item_id, 0) for npc in self.npcs.values())

    def npcs_in_room(self, room_id: str) -> list[NpcDef]:
        return [npc for npc in self.npcs.values() if npc.room == room_id]

    def listed_price(self, item_id: str) -> int:
        return self.stock_price(item_id)

    def buyback_price(self, item_id: str) -> int:
        listed = self.listed_price(item_id)
        raw = listed * float(self.pricing["buyback_multiplier"])
        rounding = self.pricing["rounding"]
        if rounding == "floor":
            return int(math.floor(raw))
        if rounding == "ceil":
            return int(math.ceil(raw))
        return int(round(raw))

    def alias_matches(self, text: str, allowed_ids: set[str] | None = None) -> list[str]:
        """Exact alias lookup only; substring fallback belongs in the parser."""
        key = self.normalize_alias(text)
        matches = list(self._alias_index.get(key, ()))
        if allowed_ids is not None:
            matches = [item_id for item_id in matches if item_id in allowed_ids]
        return sorted(set(matches))

    def feature_matches(self, text: str) -> list[str]:
        key = self.normalize_alias(text)
        return sorted(set(self._feature_alias_index.get(key, ())))

    def npc_matches(self, text: str) -> list[str]:
        key = self.normalize_alias(text)
        return sorted(set(self._npc_alias_index.get(key, ())))

    def item_is_hidden(self, item_id: str, state: Any) -> bool:
        item = self.items.get(item_id)
        if item is None or item.hidden_in is None:
            return False
        feature = self.features.get(item.hidden_in)
        if feature is None or feature.discovery_flag is None:
            return False
        return state.flags.get(feature.discovery_flag) is not True

    def item_visible(self, item_id: str, state: Any) -> bool:
        """Whether an item can currently be perceived or manipulated."""
        if item_id in state.inventory:
            return True
        if item_id in state.consumed_items or item_id in state.spent_keys:
            return False
        if item_id not in state.room_items.get(state.room, []):
            return False
        return not self.item_is_hidden(item_id, state)

    def win_satisfied(self, room: str, flags: dict[str, Any]) -> bool:
        return (
            room == self.win["room"]
            and flags.get(self.win["requires"]["flag"]) is True
        )


def _fail(path: str, message: str) -> None:
    raise WorldConfigError(f"{path}: {message}")


def _mapping(value: Any, path: str) -> dict[str, Any]:
    if not isinstance(value, dict):
        _fail(path, "expected a mapping")
    return value


def _required(mapping: dict[str, Any], key: str, path: str) -> Any:
    if key not in mapping:
        _fail(path, f"missing required key '{key}'")
    return mapping[key]


def _text(mapping: dict[str, Any], key: str, path: str) -> str:
    value = _required(mapping, key, path)
    if not isinstance(value, str) or not value.strip():
        _fail(f"{path}.{key}", "expected a non-empty string")
    return value.strip()


def _boolean(mapping: dict[str, Any], key: str, path: str, default: bool = False) -> bool:
    if key not in mapping:
        return default
    value = mapping[key]
    if not isinstance(value, bool):
        _fail(f"{path}.{key}", "expected a boolean")
    return value


def _integer(mapping: dict[str, Any], key: str, path: str) -> int:
    value = _required(mapping, key, path)
    if isinstance(value, bool) or not isinstance(value, int):
        _fail(f"{path}.{key}", "expected an integer")
    return value


def _string_list(value: Any, path: str) -> list[str]:
    if not isinstance(value, list) or any(not isinstance(v, str) or not v.strip() for v in value):
        _fail(path, "expected a list of non-empty strings")
    return [v.strip() for v in value]


def load_world(path: str | Path) -> World:
    """Read, parse and fully validate a world configuration."""
    config_path = Path(path)
    if not config_path.is_file():
        raise WorldConfigError(f"world file not found: {config_path}")

    try:
        with config_path.open("r", encoding="utf-8") as handle:
            raw = yaml.safe_load(handle)
    except yaml.YAMLError as exc:
        raise WorldConfigError(f"invalid YAML in {config_path}: {exc}") from exc

    root = _mapping(raw, "root")
    version = _integer(root, "version", "root")
    if version != 1:
        _fail("root.version", f"unsupported version {version}; expected 1")

    flags = tuple(dict.fromkeys(_string_list(_required(root, "flags", "root"), "root.flags")))
    if not flags:
        _fail("root.flags", "at least one flag must be declared")

    pricing = _mapping(_required(root, "pricing", "root"), "pricing")
    multiplier = pricing.get("buyback_multiplier")
    if not isinstance(multiplier, (int, float)) or isinstance(multiplier, bool) or not 0 < multiplier <= 1:
        _fail("pricing.buyback_multiplier", "expected a number in (0, 1]")
    rounding = pricing.get("rounding")
    if rounding not in {"floor", "round", "ceil"}:
        _fail("pricing.rounding", "expected one of floor, round, ceil")

    starting = _mapping(_required(root, "starting", "root"), "starting")
    win = _mapping(_required(root, "win", "root"), "win")
    loss = _mapping(_required(root, "loss", "root"), "loss")

    rooms_raw = _mapping(_required(root, "rooms", "root"), "rooms")
    if len(rooms_raw) != 8:
        _fail("rooms", f"expected exactly 8 rooms, found {len(rooms_raw)}")

    rooms: dict[str, RoomDef] = {}
    for room_id, value in rooms_raw.items():
        path = f"rooms.{room_id}"
        if not isinstance(room_id, str) or not room_id.strip():
            _fail("rooms", "room identifiers must be non-empty strings")
        room = _mapping(value, path)
        exits_raw = _mapping(_required(room, "exits", path), f"{path}.exits")
        exits: dict[str, ExitDef] = {}
        for direction, exit_value in exits_raw.items():
            exit_path = f"{path}.exits.{direction}"
            if isinstance(exit_value, str):
                exits[direction] = ExitDef(to=exit_value)
            else:
                exit_map = _mapping(exit_value, exit_path)
                to = _text(exit_map, "to", exit_path)
                door = exit_map.get("door")
                if door is not None and (not isinstance(door, str) or not door.strip()):
                    _fail(f"{exit_path}.door", "expected a door identifier")
                exits[direction] = ExitDef(to=to, door=door)
        on_enter_raw = room.get("on_enter")
        on_enter = None
        if on_enter_raw is not None:
            on_enter = _mapping(on_enter_raw, f"{path}.on_enter")
            allowed = {"requires_flag", "health_delta_if_missing", "message"}
            unknown = set(on_enter) - allowed
            if unknown:
                _fail(f"{path}.on_enter", f"unknown keys: {sorted(unknown)}")
            if on_enter.get("requires_flag") not in flags:
                _fail(f"{path}.on_enter.requires_flag", "unknown flag")
            delta = on_enter.get("health_delta_if_missing", 0)
            if isinstance(delta, bool) or not isinstance(delta, int) or delta > 0:
                _fail(f"{path}.on_enter.health_delta_if_missing", "expected a non-positive integer")
            _text(on_enter, "message", f"{path}.on_enter")
        rooms[room_id] = RoomDef(
            id=room_id,
            name=_text(room, "name", path),
            description=_text(room, "description", path),
            exits=exits,
            on_enter=on_enter,
        )

    for room_id, room in rooms.items():
        for direction, exit_def in room.exits.items():
            if exit_def.to not in rooms:
                _fail(f"rooms.{room_id}.exits.{direction}.to", f"unknown room '{exit_def.to}'")

    doors_raw = _mapping(_required(root, "doors", "root"), "doors")
    if len(doors_raw) != 2:
        _fail("doors", f"expected exactly 2 locked doors, found {len(doors_raw)}")
    doors: dict[str, DoorDef] = {}
    door_refs: dict[str, list[tuple[str, str, str]]] = {}
    for door_id, value in doors_raw.items():
        path = f"doors.{door_id}"
        door = _mapping(value, path)
        doors[door_id] = DoorDef(
            id=door_id,
            name=_text(door, "name", path),
            key_item=_text(door, "key_item", path),
            consumes_key=_boolean(door, "consumes_key", path, default=True),
            locked_message=_text(door, "locked_message", path),
            unlock_message=_text(door, "unlock_message", path),
        )
        door_refs[door_id] = []
    for room_id, room in rooms.items():
        for direction, exit_def in room.exits.items():
            if exit_def.door is not None:
                if exit_def.door not in doors:
                    _fail(f"rooms.{room_id}.exits.{direction}.door", f"unknown door '{exit_def.door}'")
                door_refs[exit_def.door].append((room_id, direction, exit_def.to))
    for door_id, refs in door_refs.items():
        if len(refs) != 2:
            _fail(f"doors.{door_id}", f"expected exactly 2 exits using this door, found {len(refs)}")
        first, second = refs
        if first[0] != second[2] or first[2] != second[0]:
            _fail(f"doors.{door_id}", "door exits are not reciprocal between two rooms")

    items_raw = _mapping(_required(root, "items", "root"), "items")
    if len(items_raw) != 12:
        _fail("items", f"expected exactly 12 items, found {len(items_raw)}")
    items: dict[str, ItemDef] = {}
    alias_index: dict[str, list[str]] = {}
    for item_id, value in items_raw.items():
        path = f"items.{item_id}"
        item = _mapping(value, path)
        portable = _boolean(item, "portable", path)
        consumable = _boolean(item, "consumable", path)
        if consumable and not portable:
            _fail(path, "a consumable item must also be portable")
        base_price = _integer(item, "base_price", path)
        if base_price < 0:
            _fail(f"{path}.base_price", "cannot be negative")
        location = _text(item, "location", path)
        hidden_in = item.get("hidden_in")
        if hidden_in is not None and (not isinstance(hidden_in, str) or not hidden_in.strip()):
            _fail(f"{path}.hidden_in", "expected a feature identifier")
        aliases = tuple(dict.fromkeys([item_id.replace("_", " "), _text(item, "name", path).lower()] +
                                      _string_list(_required(item, "aliases", path), f"{path}.aliases")))
        items[item_id] = ItemDef(
            id=item_id,
            name=_text(item, "name", path),
            portable=portable,
            consumable=consumable,
            location=location,
            base_price=base_price,
            aliases=aliases,
            description=_text(item, "description", path),
            look_text=_text(item, "look_text", path),
            hidden_in=hidden_in,
        )
        for alias in aliases:
            key = World.normalize_alias(alias)
            if key:
                alias_index.setdefault(key, []).append(item_id)

    for item in items.values():
        if item.location != "stock" and item.location not in rooms:
            _fail(f"items.{item.id}.location", f"unknown room or 'stock': {item.location}")

    for door in doors.values():
        key_item = items.get(door.key_item)
        if key_item is None:
            _fail(f"doors.{door.id}.key_item", f"unknown item '{door.key_item}'")
        if not key_item.portable or key_item.consumable:
            _fail(f"doors.{door.id}.key_item", "door keys must be portable and non-consumable")

    npcs_raw = _mapping(_required(root, "npcs", "root"), "npcs")
    if len(npcs_raw) != 1:
        _fail("npcs", f"expected exactly 1 shopkeeper, found {len(npcs_raw)}")
    npcs: dict[str, NpcDef] = {}
    npc_alias_index: dict[str, list[str]] = {}
    declared_stock: set[str] = set()
    for npc_id, value in npcs_raw.items():
        path = f"npcs.{npc_id}"
        npc = _mapping(value, path)
        room_id = _text(npc, "room", path)
        if room_id not in rooms:
            _fail(f"{path}.room", f"unknown room '{room_id}'")
        stock_raw = _mapping(_required(npc, "stock", path), f"{path}.stock")
        stock: dict[str, int] = {}
        for item_id, price in stock_raw.items():
            item_path = f"{path}.stock.{item_id}"
            if item_id not in items:
                _fail(item_path, f"unknown item '{item_id}'")
            if isinstance(price, bool) or not isinstance(price, int) or price < 0:
                _fail(item_path, "price must be a non-negative integer")
            if not items[item_id].portable:
                _fail(item_path, "non-portable items cannot be stocked")
            if items[item_id].location != "stock":
                _fail(item_path, f"item location must be 'stock', found '{items[item_id].location}'")
            if item_id in declared_stock:
                _fail(item_path, "item is stocked by more than one NPC")
            declared_stock.add(item_id)
            stock[item_id] = price
        quantities_raw = _mapping(
            _required(npc, "stock_quantities", path), f"{path}.stock_quantities"
        )
        if set(quantities_raw) != set(stock):
            _fail(f"{path}.stock_quantities", "must list exactly the stocked items")
        stock_quantities: dict[str, int] = {}
        for item_id, quantity in quantities_raw.items():
            item_path = f"{path}.stock_quantities.{item_id}"
            if isinstance(quantity, bool) or not isinstance(quantity, int) or quantity < 0:
                _fail(item_path, "quantity must be a non-negative integer")
            stock_quantities[item_id] = quantity
        npc_name = _text(npc, "name", path)
        npc_aliases = tuple(dict.fromkeys(
            [npc_id.replace("_", " "), npc_name.lower()]
            + _string_list(npc.get("aliases", []), f"{path}.aliases")
        ))
        for alias in npc_aliases:
            key = World.normalize_alias(alias)
            if key:
                npc_alias_index.setdefault(key, []).append(npc_id)
        npcs[npc_id] = NpcDef(
            id=npc_id,
            name=npc_name,
            aliases=npc_aliases,
            room=room_id,
            personality=_text(npc, "personality", path),
            greeting=_text(npc, "greeting", path),
            discount_policy=_text(npc, "discount_policy", path),
            stock=stock,
            stock_quantities=stock_quantities,
        )
    for item in items.values():
        if item.location == "stock" and item.id not in declared_stock:
            _fail(f"items.{item.id}.location", "stock item is not listed in any NPC stock")

    features_raw = _mapping(root.get("features", {}), "features")
    features: dict[str, FeatureDef] = {}
    feature_alias_index: dict[str, list[str]] = {}
    for feature_id, value in features_raw.items():
        path = f"features.{feature_id}"
        if not isinstance(feature_id, str) or not feature_id.strip():
            _fail("features", "feature identifiers must be non-empty strings")
        feature = _mapping(value, path)
        room_id = _text(feature, "room", path)
        if room_id not in rooms:
            _fail(f"{path}.room", f"unknown room '{room_id}'")
        kind = feature.get("kind", "scenery")
        if kind not in {"scenery", "shop", "door"}:
            _fail(f"{path}.kind", "expected 'scenery', 'shop' or 'door'")
        look_text = feature.get("look_text", "")
        if not isinstance(look_text, str):
            _fail(f"{path}.look_text", "expected a string")
        if kind in {"scenery", "door"} and not look_text.strip():
            _fail(f"{path}.look_text", f"{kind} requires a non-empty look_text")
        linked_door = feature.get("linked_door")
        if kind == "door" and linked_door not in doors:
            _fail(f"{path}.linked_door", "door features require a known linked_door")
        if linked_door is not None and linked_door not in doors:
            _fail(f"{path}.linked_door", f"unknown door '{linked_door}'")
        look_text_when_locked = feature.get("look_text_when_locked", "")
        look_text_when_unlocked = feature.get("look_text_when_unlocked", "")
        for key, value in (
            ("look_text_when_locked", look_text_when_locked),
            ("look_text_when_unlocked", look_text_when_unlocked),
        ):
            if not isinstance(value, str):
                _fail(f"{path}.{key}", "expected a string")
        if linked_door is not None and not (
            look_text_when_locked.strip() and look_text_when_unlocked.strip()
        ):
            _fail(path, "linked features require both locked and unlocked look texts")
        discovers_item = feature.get("discovers_item")
        discovery_flag = feature.get("discovery_flag")
        if (discovers_item is None) != (discovery_flag is None):
            _fail(path, "discovers_item and discovery_flag must be declared together")
        if discovers_item is not None:
            if discovers_item not in items:
                _fail(f"{path}.discovers_item", f"unknown item '{discovers_item}'")
            if not items[discovers_item].portable:
                _fail(f"{path}.discovers_item", "discovered item must be portable")
            if items[discovers_item].location != room_id:
                _fail(f"{path}.discovers_item", "discovered item must start in the feature's room")
            if discovery_flag not in flags:
                _fail(f"{path}.discovery_flag", "unknown flag")
            _text(feature, "discovery_message", path)
        discovered_look_text = feature.get("discovered_look_text", "")
        if not isinstance(discovered_look_text, str):
            _fail(f"{path}.discovered_look_text", "expected a string")
        aliases = tuple(dict.fromkeys(
            [feature_id.replace("_", " "), _text(feature, "name", path).lower()]
            + _string_list(_required(feature, "aliases", path), f"{path}.aliases")
        ))
        features[feature_id] = FeatureDef(
            id=feature_id,
            name=_text(feature, "name", path),
            room=room_id,
            aliases=aliases,
            look_text=look_text.strip(),
            kind=kind,
            linked_door=linked_door,
            look_text_when_locked=look_text_when_locked.strip(),
            look_text_when_unlocked=look_text_when_unlocked.strip(),
            discovers_item=discovers_item,
            discovery_flag=discovery_flag,
            discovery_message=feature.get("discovery_message", ""),
            discovered_look_text=discovered_look_text.strip(),
        )
        for alias in aliases:
            key = World.normalize_alias(alias)
            if key:
                feature_alias_index.setdefault(key, []).append(feature_id)
        if kind == "shop" and not [
            npc for npc in npcs.values() if npc.room == room_id and npc.stock
        ]:
            _fail(path, "a shop feature requires an NPC with stock in its room")

    for item in items.values():
        if item.hidden_in is not None:
            feature = features.get(item.hidden_in)
            if feature is None:
                _fail(f"items.{item.id}.hidden_in", f"unknown feature '{item.hidden_in}'")
            if feature.room != item.location:
                _fail(f"items.{item.id}.hidden_in", "hidden item must start in the feature's room")
            if feature.discovers_item != item.id:
                _fail(f"items.{item.id}.hidden_in", "feature must declare this hidden item")

    interactions_raw = _mapping(_required(root, "item_interactions", "root"), "item_interactions")
    interactions: dict[str, InteractionDef] = {}
    allowed_requirement_keys = {
        "inventory", "flags_all", "flags_false", "room", "health_below", "health_above"
    }
    for item_id, value in interactions_raw.items():
        path = f"item_interactions.{item_id}"
        if item_id not in items:
            _fail(path, f"unknown item '{item_id}'")
        interaction = _mapping(value, path)
        requires = _mapping(interaction.get("requires", {}), f"{path}.requires")
        unknown = set(requires) - allowed_requirement_keys
        if unknown:
            _fail(f"{path}.requires", f"unknown keys: {sorted(unknown)}")
        if "inventory" in requires:
            for required_item in _string_list(requires["inventory"], f"{path}.requires.inventory"):
                if required_item not in items or not items[required_item].portable:
                    _fail(f"{path}.requires.inventory", f"unknown or non-portable item '{required_item}'")
        for key in ("flags_all", "flags_false"):
            if key in requires:
                flag_map = _mapping(requires[key], f"{path}.requires.{key}")
                for flag_name, flag_value in flag_map.items():
                    if flag_name not in flags:
                        _fail(f"{path}.requires.{key}.{flag_name}", "unknown flag")
                    if not isinstance(flag_value, bool):
                        _fail(f"{path}.requires.{key}.{flag_name}", "expected a boolean")
        if "room" in requires and requires["room"] not in rooms:
            _fail(f"{path}.requires.room", f"unknown room '{requires['room']}'")
        for key in ("health_below", "health_above"):
            if key in requires and (
                isinstance(requires[key], bool) or not isinstance(requires[key], int)
            ):
                _fail(f"{path}.requires.{key}", "expected an integer")
        sets_flags = _mapping(interaction.get("sets_flags", {}), f"{path}.sets_flags")
        for flag_name, flag_value in sets_flags.items():
            if flag_name not in flags:
                _fail(f"{path}.sets_flags.{flag_name}", "unknown flag")
            if not isinstance(flag_value, bool):
                _fail(f"{path}.sets_flags.{flag_name}", "expected a boolean")
        health_delta = interaction.get("health_delta", 0)
        if isinstance(health_delta, bool) or not isinstance(health_delta, int):
            _fail(f"{path}.health_delta", "expected an integer")
        consume = _boolean(interaction, "consume", path)
        if consume and not items[item_id].consumable:
            _fail(f"{path}.consume", "item is not marked consumable")
        repeat_message = interaction.get("repeat_message", "")
        if not isinstance(repeat_message, str):
            _fail(f"{path}.repeat_message", "expected a string")
        interactions[item_id] = InteractionDef(
            item_id=item_id,
            requires=requires,
            sets_flags=sets_flags,
            health_delta=health_delta,
            consume=consume,
            message=_text(interaction, "message", path),
            repeat_message=repeat_message.strip(),
        )

    start_room = _text(starting, "room", "starting")
    if start_room not in rooms:
        _fail("starting.room", f"unknown room '{start_room}'")
    max_health = _integer(starting, "max_health", "starting")
    if max_health < 1:
        _fail("starting.max_health", "must be at least 1")
    start_health = _integer(starting, "health", "starting")
    if not 0 < start_health <= max_health:
        _fail("starting.health", f"must be between 1 and {max_health}")
    start_coins = _integer(starting, "coins", "starting")
    if start_coins < 0:
        _fail("starting.coins", "cannot be negative")
    capacity = _integer(starting, "inventory_capacity", "starting")
    if capacity < 1:
        _fail("starting.inventory_capacity", "must be at least 1")

    win_room = _text(win, "room", "win")
    if win_room not in rooms:
        _fail("win.room", f"unknown room '{win_room}'")
    win_requires = _mapping(_required(win, "requires", "win"), "win.requires")
    win_flag = _text(win_requires, "flag", "win.requires")
    if win_flag not in flags:
        _fail("win.requires.flag", "unknown flag")
    _text(win, "message", "win")

    loss_health = _integer(loss, "health_at_most", "loss")
    if loss_health > 0:
        _fail("loss.health_at_most", "must be zero or negative")
    _text(loss, "message", "loss")

    return World(
        version=version,
        title=_text(root, "title", "root"),
        genre=_text(root, "genre", "root"),
        tagline=_text(root, "tagline", "root"),
        flags=flags,
        pricing=pricing,
        starting=starting,
        win=win,
        loss=loss,
        rooms=rooms,
        items=items,
        doors=doors,
        npcs=npcs,
        features=features,
        interactions=interactions,
        _alias_index={key: tuple(sorted(set(values))) for key, values in alias_index.items()},
        _feature_alias_index={
            key: tuple(sorted(set(values))) for key, values in feature_alias_index.items()
        },
        _npc_alias_index={
            key: tuple(sorted(set(values))) for key, values in npc_alias_index.items()
        },
    )
