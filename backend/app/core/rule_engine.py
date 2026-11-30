"""Deterministic validation. This module never calls an LLM."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any

from ..models.actions import Action
from .world_loader import DoorDef, InteractionDef, World


@dataclass(frozen=True)
class ValidationResult:
    valid: bool
    reason: str | None = None


def _ok() -> ValidationResult:
    return ValidationResult(True, None)


def _reject(reason: str) -> ValidationResult:
    return ValidationResult(False, reason)


class RuleEngine:
    """Validate proposed actions against the latest authoritative state."""

    def __init__(self, world: World) -> None:
        self.world = world

    def validate(self, action: Action, state: GameState) -> ValidationResult:
        if state.status != "playing":
            return _reject(f"The game has already ended ({state.status}).")
        handler = getattr(self, f"_validate_{action.type}", None)
        if handler is None:
            return _reject(f"Unknown action type: {action.type}")
        return handler(action.args, state)

    @staticmethod
    def _arg(args: dict[str, Any], key: str) -> Any:
        return args.get(key)

    @staticmethod
    def _string_arg(args: dict[str, Any], key: str) -> tuple[str | None, str | None]:
        value = args.get(key)
        if value is None:
            return None, f"Missing '{key}' argument."
        if not isinstance(value, str) or not value.strip():
            return None, f"'{key}' must be a non-empty string."
        return value.strip(), None

    def _item_name(self, item_id: str) -> str:
        return self.world.items[item_id].name

    def _validate_move(self, args: dict[str, Any], state: GameState) -> ValidationResult:
        direction, error = self._string_arg(args, "direction")
        if error:
            return _reject(error)
        exit_def = self.world.rooms[state.room].exits.get(direction or "")
        if exit_def is None:
            return _reject(f"There is no '{direction}' exit from {self.world.rooms[state.room].name}.")
        if exit_def.door is not None and exit_def.door not in state.unlocked_doors:
            door = self.world.doors[exit_def.door]
            if door.key_item not in state.inventory:
                return _reject(door.locked_message)
        return _ok()

    def _validate_take(self, args: dict[str, Any], state: GameState) -> ValidationResult:
        item_id, error = self._string_arg(args, "item")
        if error:
            return _reject(error)
        item = self.world.items.get(item_id or "")
        if item is None:
            return _reject(f"Unknown item: {item_id}")
        if item_id in state.inventory:
            return _reject(f"You already have the {item.name}.")
        if not self.world.item_visible(item_id, state):
            return _reject(f"The {item.name} is not here.")
        if not item.portable:
            return _reject(f"The {item.name} is fixed in place and cannot be taken.")
        if len(state.inventory) >= self.world.starting["inventory_capacity"]:
            return _reject("Your inventory is full. Drop or sell something first.")
        return _ok()

    def _validate_drop(self, args: dict[str, Any], state: GameState) -> ValidationResult:
        item_id, error = self._string_arg(args, "item")
        if error:
            return _reject(error)
        item = self.world.items.get(item_id or "")
        if item is None:
            return _reject(f"Unknown item: {item_id}")
        if not item.portable:
            return _reject(f"The {item.name} cannot be dropped because it cannot be carried.")
        if item_id not in state.inventory:
            return _reject(f"You do not have the {item.name}.")
        return _ok()

    def _matching_doors(
        self, item_id: str, state: GameState, direction: str | None
    ) -> tuple[list[tuple[str, DoorDef]], str | None]:
        exits = self.world.rooms[state.room].exits
        if direction is not None:
            exit_def = exits.get(direction)
            if exit_def is None:
                return [], f"There is no '{direction}' exit from {self.world.rooms[state.room].name}."
            if exit_def.door is None:
                return [], f"There is no lock on the {direction} exit."
            door = self.world.doors[exit_def.door]
            if door.key_item != item_id:
                return [], f"The {self._item_name(item_id)} does not fit the {door.name}."
            if door.id in state.unlocked_doors:
                return [], f"The {door.name} is already unlocked."
            return [(direction, door)], None
        matches: list[tuple[str, DoorDef]] = []
        for exit_direction, exit_def in exits.items():
            if exit_def.door is None:
                continue
            door = self.world.doors[exit_def.door]
            if door.key_item == item_id and door.id not in state.unlocked_doors:
                matches.append((exit_direction, door))
        return matches, None

    def _check_requires(
        self, interaction: InteractionDef, state: GameState
    ) -> ValidationResult:
        requires = interaction.requires
        if "room" in requires and state.room != requires["room"]:
            return _reject(
                f"You need to be in {self.world.rooms[requires['room']].name} to do that."
            )
        for item_id in requires.get("inventory", []):
            if item_id not in state.inventory:
                return _reject(f"You need the {self._item_name(item_id)} first.")
        for flag_name, expected in requires.get("flags_all", {}).items():
            if state.flags.get(flag_name) is not expected:
                return _reject(f"That will not work until '{flag_name}' is ready.")
        for flag_name, forbidden in requires.get("flags_false", {}).items():
            if forbidden and state.flags.get(flag_name) is True:
                return _reject(
                    interaction.repeat_message
                    or f"That cannot be done while '{flag_name}' is true."
                )
        if "health_below" in requires and state.health >= requires["health_below"]:
            return _reject("You are already at full strength.")
        if "health_above" in requires and state.health <= requires["health_above"]:
            return _reject("You are too weak for that.")
        return _ok()

    def _validate_use_target(
        self, target_id: str, item_id: str, state: GameState
    ) -> ValidationResult:
        """Targets are validated in the current room before any prerequisites."""
        if target_id == item_id:
            return _reject("You cannot use an item on itself.")
        if target_id in self.world.features:
            feature = self.world.features[target_id]
            if feature.room != state.room:
                return _reject(f"The {feature.name} is not here.")
            return _ok()
        if target_id in self.world.npcs:
            npc = self.world.npcs[target_id]
            if npc.room != state.room:
                return _reject(f"{npc.name} is not here.")
            return _ok()
        if target_id in self.world.items:
            item = self.world.items[target_id]
            if target_id in state.stock and self.world.npcs_in_room(state.room):
                return _ok()
            if not self.world.item_visible(target_id, state):
                return _reject(f"The {item.name} is not here.")
            return _ok()
        return _reject(f"Unknown target: {target_id}")

    def _validate_use(self, args: dict[str, Any], state: GameState) -> ValidationResult:
        item_id, error = self._string_arg(args, "item")
        if error:
            return _reject(error)
        item = self.world.items.get(item_id or "")
        if item is None:
            return _reject(f"Unknown item: {item_id}")
        if item.portable and item_id not in state.inventory:
            return _reject(f"You do not have the {item.name}.")
        if not item.portable and not self.world.item_visible(item_id, state):
            return _reject(f"The {item.name} is not here.")

        target_id: str | None = None
        if "target" in args:
            target_id, target_error = self._string_arg(args, "target")
            if target_error:
                return _reject(target_error)
            location = self._validate_use_target(target_id or "", item_id, state)
            if not location.valid:
                return location

        direction = args.get("direction")
        if direction is not None and not isinstance(direction, str):
            return _reject("'direction' must be a string.")
        linked_door = None
        if target_id in self.world.features:
            linked_door = self.world.features[target_id].linked_door
        if target_id is None or linked_door is not None:
            matches, door_error = self._matching_doors(item_id, state, direction)
            if door_error:
                return _reject(door_error)
            if matches:
                if len(matches) > 1 and direction is None:
                    return _reject("More than one door fits that key; name a direction.")
                return _ok()

        interaction = self.world.interactions.get(item_id)
        if interaction is None:
            return _reject(f"There is nothing useful to do with the {item.name} here.")
        return self._check_requires(interaction, state)

    def _validate_talk(self, args: dict[str, Any], state: GameState) -> ValidationResult:
        npc_id = args.get("npc")
        if npc_id is not None:
            if not isinstance(npc_id, str) or npc_id not in self.world.npcs:
                return _reject(f"Unknown NPC: {npc_id}")
            if self.world.npcs[npc_id].room != state.room:
                return _reject(f"{self.world.npcs[npc_id].name} is not here.")
        else:
            if not self.world.npcs_in_room(state.room):
                return _reject("There is nobody here to talk to.")
        text = args.get("text")
        if text is not None and (not isinstance(text, str) or len(text) > 300):
            return _reject("That message is too long.")
        return _ok()

    def _validate_trade(self, args: dict[str, Any], state: GameState) -> ValidationResult:
        side, error = self._string_arg(args, "side")
        if error:
            return _reject(error)
        if side not in {"buy", "sell"}:
            return _reject("'side' must be 'buy' or 'sell'.")
        item_id, error = self._string_arg(args, "item")
        if error:
            return _reject(error)
        item = self.world.items.get(item_id or "")
        if item is None or not item.portable:
            return _reject(f"Unknown or untradeable item: {item_id}")
        npcs_here = self.world.npcs_in_room(state.room)
        if not npcs_here:
            return _reject("You need a shopkeeper to trade.")
        if side == "buy":
            stocked = [
                npc
                for npc in npcs_here
                if item_id in npc.stock and state.stock.get(item_id, 0) > 0
            ]
            if not stocked:
                return _reject(f"The {item.name} is not in stock.")
            price = stocked[0].stock[item_id]
            if state.coins < price:
                return _reject(f"You need {price} coins; you have {state.coins}.")
            if len(state.inventory) >= self.world.starting["inventory_capacity"]:
                return _reject("Your inventory is full. Drop or sell something first.")
            return _ok()
        if item_id not in state.inventory:
            return _reject(f"You do not have the {item.name} to sell.")
        return _ok()

    def _validate_look(self, args: dict[str, Any], state: GameState) -> ValidationResult:
        target = args.get("target")
        if target is None:
            return _ok()
        if not isinstance(target, str) or not target.strip():
            return _reject("'target' must be a non-empty string.")
        target = target.strip()
        if target in self.world.rooms[state.room].exits:
            return _ok()
        if target in self.world.features:
            feature = self.world.features[target]
            if feature.room != state.room:
                return _reject(f"The {feature.name} is not here.")
            return _ok()
        if target in self.world.items:
            item = self.world.items[target]
            visible = self.world.item_visible(target, state) or (
                target in state.stock and self.world.npcs_in_room(state.room)
            )
            if not visible and item.portable:
                return _reject(f"You do not see the {item.name} here.")
            if not visible:
                return _reject(f"The {item.name} is not here.")
            return _ok()
        if target in self.world.npcs:
            if self.world.npcs[target].room != state.room:
                return _reject(f"{self.world.npcs[target].name} is not here.")
            return _ok()
        return _reject(f"Unknown target: {target}")

    def _validate_inventory(self, args: dict[str, Any], state: GameState) -> ValidationResult:
        return _ok()
