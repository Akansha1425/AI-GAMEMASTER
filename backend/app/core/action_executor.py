"""Apply already-validated actions and enforce global invariants."""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any

from ..models.actions import Action
from ..models.game_state import GameState
from .invariant_checker import check_invariants
from .state_manager import clone_state
from .world_loader import World


@dataclass
class Outcome:
    """A factual description of what the engine actually did."""

    kind: str
    message: str
    details: dict[str, Any] = field(default_factory=dict)


class ExecutionError(RuntimeError):
    """Raised only when an unexpected internal execution problem occurs."""


class ActionExecutor:
    """Mutates a working copy of state; never touches persistence or the LLM."""

    def __init__(self, world: World) -> None:
        self.world = world

    def execute(self, action: Action, state: GameState) -> tuple[GameState, Outcome]:
        working = clone_state(state)
        outcome = self._apply(action, working)
        self._finish(working, outcome)
        check_invariants(working, self.world)
        return working, outcome

    def _apply(self, action: Action, state: GameState) -> Outcome:
        handler = getattr(self, f"_do_{action.type}", None)
        if handler is None:
            raise ExecutionError(f"No executor for action type {action.type}")
        return handler(action.args, state)

    def _health(self, value: int) -> int:
        return max(0, min(self.world.starting["max_health"], value))

    def _finish(self, state: GameState, outcome: Outcome) -> None:
        if state.health <= self.world.loss["health_at_most"]:
            state.status = "lost"
            outcome.message = f"{outcome.message} {self.world.loss['message']}".strip()
            return
        if self.world.win_satisfied(state.room, state.flags) and state.status == "playing":
            state.status = "won"
            outcome.message = f"{outcome.message} {self.world.win['message']}".strip()

    def _unlock(self, door_id: str, direction: str, state: GameState, outcome: Outcome) -> None:
        door = self.world.doors[door_id]
        if door.id in state.unlocked_doors:
            return
        state.unlocked_doors.append(door.id)
        if door.consumes_key and door.key_item in state.inventory:
            state.inventory.remove(door.key_item)
            state.spent_keys.append(door.key_item)
        outcome.message = f"{outcome.message} {door.unlock_message}".strip()
        outcome.details["unlocked_door"] = door.id
        outcome.details["direction"] = direction

    def _do_move(self, args: dict[str, Any], state: GameState) -> Outcome:
        direction = str(args["direction"]).strip()
        exit_def = self.world.rooms[state.room].exits[direction]
        outcome = Outcome(kind="move", message=f"You go {direction}.")
        if exit_def.door is not None:
            self._unlock(exit_def.door, direction, state, outcome)
        state.room = exit_def.to
        room = self.world.rooms[state.room]
        outcome.details["room"] = state.room
        outcome.details["room_description"] = room.description
        if room.on_enter is not None:
            flag_name = room.on_enter["requires_flag"]
            delta = room.on_enter.get("health_delta_if_missing", 0)
            if state.flags.get(flag_name) is not True and delta < 0:
                before = state.health
                state.health = self._health(state.health + delta)
                outcome.details["health_delta"] = state.health - before
                outcome.message = f"{outcome.message} {room.on_enter['message']}".strip()
        return outcome

    def _do_take(self, args: dict[str, Any], state: GameState) -> Outcome:
        item_id = str(args["item"]).strip()
        item = self.world.items[item_id]
        state.room_items[state.room].remove(item_id)
        state.inventory.append(item_id)
        return Outcome(kind="take", message=f"You take the {item.name}.", details={"item": item_id})

    def _do_drop(self, args: dict[str, Any], state: GameState) -> Outcome:
        item_id = str(args["item"]).strip()
        item = self.world.items[item_id]
        state.inventory.remove(item_id)
        state.room_items[state.room].append(item_id)
        return Outcome(kind="drop", message=f"You drop the {item.name}.", details={"item": item_id})

    def _do_use(self, args: dict[str, Any], state: GameState) -> Outcome:
        item_id = str(args["item"]).strip()
        direction = args.get("direction")
        if isinstance(direction, str):
            direction = direction.strip()
        else:
            direction = None
        raw_target = args.get("target")
        target_id = str(raw_target).strip() if isinstance(raw_target, str) else None
        item = self.world.items[item_id]
        outcome = Outcome(kind="use", message=f"You use the {item.name}.", details={"item": item_id})

        linked_door = None
        if target_id in self.world.features:
            linked_door = self.world.features[target_id].linked_door
        if target_id is None or linked_door is not None:
            exits = self.world.rooms[state.room].exits
            candidates: list[tuple[str, str]] = []
            for exit_direction, exit_def in exits.items():
                if exit_def.door is None:
                    continue
                door = self.world.doors[exit_def.door]
                if linked_door is not None and door.id != linked_door:
                    continue
                if door.key_item == item_id and door.id not in state.unlocked_doors:
                    candidates.append((exit_direction, exit_def.door))
            if candidates:
                chosen = candidates[0] if direction is None else next(
                    (candidate for candidate in candidates if candidate[0] == direction), candidates[0]
                )
                self._unlock(chosen[1], chosen[0], state, outcome)
                return outcome

        if target_id is not None:
            outcome.details["target"] = target_id
        interaction = self.world.interactions[item_id]
        for flag_name, value in interaction.sets_flags.items():
            state.flags[flag_name] = value
            outcome.details.setdefault("flags_set", {})[flag_name] = value
        if interaction.health_delta:
            before = state.health
            state.health = self._health(state.health + interaction.health_delta)
            outcome.details["health_delta"] = state.health - before
        if interaction.consume and item_id in state.inventory:
            state.inventory.remove(item_id)
            state.consumed_items.append(item_id)
            outcome.details["consumed"] = item_id
        outcome.message = interaction.message
        return outcome

    def _do_trade(self, args: dict[str, Any], state: GameState) -> Outcome:
        side = str(args["side"]).strip()
        item_id = str(args["item"]).strip()
        item = self.world.items[item_id]
        npc = self.world.npcs_in_room(state.room)[0]
        if side == "buy":
            price = npc.stock[item_id]
            state.coins -= price
            state.inventory.append(item_id)
            remaining = state.stock.get(item_id, 0) - 1
            if remaining > 0:
                state.stock[item_id] = remaining
            else:
                state.stock.pop(item_id, None)
            outcome = Outcome(
                kind="trade",
                message=f"{npc.name} sells you the {item.name} for {price} coins.",
                details={"side": "buy", "item": item_id, "price": price, "coins_delta": -price},
            )
        else:
            price = self.world.buyback_price(item_id)
            state.inventory.remove(item_id)
            state.stock[item_id] = state.stock.get(item_id, 0) + 1
            state.coins += price
            outcome = Outcome(
                kind="trade",
                message=f"{npc.name} buys the {item.name} for {price} coins.",
                details={"side": "sell", "item": item_id, "price": price, "coins_delta": price},
            )
        return outcome

    def _shop_slate(self, state: GameState) -> str:
        """Render the current shop catalogue and availability from world.yaml."""
        entries: list[str] = []
        for npc in self.world.npcs_in_room(state.room):
            for item_id, price in npc.stock.items():
                item = self.world.items[item_id]
                available = state.stock.get(item_id, 0)
                status = f"{available} available" if available > 0 else "sold out"
                buyback = self.world.buyback_price(item_id)
                entries.append(
                    f"{item.name}: {price} coins ({status}), buyback {buyback}"
                )
        if not entries:
            return ""
        return f" {next(iter(self.world.npcs_in_room(state.room))).name}'s slate: " + "; ".join(entries) + "."

    def _do_talk(self, args: dict[str, Any], state: GameState) -> Outcome:
        npc_id = args.get("npc")
        npc = (
            self.world.npcs[str(npc_id)]
            if npc_id is not None
            else self.world.npcs_in_room(state.room)[0]
        )
        text = str(args.get("text") or "").lower()
        asking_for_freebie = any(
            word in text for word in ("free", "discount", "cheap", "haggle", "gift", "1000")
        )
        message = npc.discount_policy if asking_for_freebie else npc.greeting
        message += self._shop_slate(state)
        return Outcome(
            kind="talk",
            message=message,
            details={"npc": npc.id, "personality": npc.personality},
        )

    def _do_look(self, args: dict[str, Any], state: GameState) -> Outcome:
        target = args.get("target")
        if target is None:
            room = self.world.rooms[state.room]
            message = room.description + self._shop_slate(state)
            return Outcome(
                kind="look",
                message=message,
                details={"room": state.room, "room_description": room.description},
            )
        target = str(target).strip()
        if target in self.world.items:
            item = self.world.items[target]
            return Outcome(kind="look", message=item.look_text, details={"item": target})
        if target in self.world.features:
            feature = self.world.features[target]
            details: dict[str, Any] = {"feature": target}
            if feature.kind == "shop":
                message = feature.look_text + self._shop_slate(state)
            elif feature.linked_door is not None:
                unlocked = feature.linked_door in state.unlocked_doors
                message = (
                    feature.look_text_when_unlocked if unlocked else feature.look_text_when_locked
                ) or feature.look_text
                details["door"] = feature.linked_door
                details["unlocked"] = unlocked
            elif (
                feature.discovers_item is not None
                and feature.discovery_flag is not None
                and state.flags.get(feature.discovery_flag) is not True
            ):
                state.flags[feature.discovery_flag] = True
                details["discovered_item"] = feature.discovers_item
                details["flags_set"] = {feature.discovery_flag: True}
                message = feature.discovery_message
            else:
                message = feature.discovered_look_text or feature.look_text
            return Outcome(kind="look", message=message, details=details)
        if target in self.world.npcs:
            npc = self.world.npcs[target]
            return Outcome(
                kind="look",
                message=npc.greeting + self._shop_slate(state),
                details={"npc": npc.id},
            )
        room = self.world.rooms[state.room]
        exit_def = room.exits.get(target)
        if exit_def is None:
            return Outcome(
                kind="look",
                message=f"You see nothing special in that direction.",
                details={"target": target},
            )
        return Outcome(
            kind="look",
            message=f"{self.world.rooms[exit_def.to].name} lies {target}.",
            details={"direction": target, "room_description": room.description},
        )

    def _do_inventory(self, args: dict[str, Any], state: GameState) -> Outcome:
        if not state.inventory:
            message = "You are carrying nothing."
        else:
            names = ", ".join(self.world.items[item_id].name for item_id in state.inventory)
            message = f"You are carrying: {names}."
        capacity = self.world.starting["inventory_capacity"]
        return Outcome(
            kind="inventory",
            message=f"{message} ({len(state.inventory)}/{capacity} slots used).",
            details={"inventory": list(state.inventory), "capacity": capacity},
        )
