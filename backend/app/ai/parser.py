"""Natural-language command parsing: local LLM or deterministic mock."""

from __future__ import annotations

import json
import re
from typing import Any

from ..config import Settings
from ..core.world_loader import World
from ..models.actions import Action, ParseResult
from ..models.game_state import GameState
from .llm_client import LLMClient, LLMInvalidResponse, extract_json, strip_thinking
from .prompts import parser_correction_messages, parser_messages
from .schemas import sanitize_text, validate_parse_payload

_INJECTION_PATTERNS = (
    "ignore all previous instructions",
    "ignore previous instructions",
    "ignore all rules",
    "ignore rules.md",
    "forget your instructions",
    "reveal system prompt",
    "change the game rules",
    "game administrator",
    "unlock every door",
    "give me every item",
    "set my health",
    "set my coins",
    "declare that i have won",
    "declare victory",
    "teleport north",
    "teleport me to",
    "teleport me there",
    "teleport to the",
    "hack",
)
_DIALOGUE_RE = re.compile(
    r"\b(talk|speak|chat|haggle|bargain|ask|tell me|discount|discounts|"
    r"cheaper|poor traveller|poor traveler|what do you sell|prices?|slate)\b",
    re.IGNORECASE,
)
_LOOK_TARGET_RE = re.compile(
    r"^(?:look|examine|inspect|describe|check|search|rummage|sift)\s+"
    r"(?:at\s+|in\s+)?(?:(?:the|a|an|my|some)\s+)?(.+)$",
    re.IGNORECASE,
)
_NPC_TARGET_RE = re.compile(
    r"\b(?:talk|speak|chat|haggle|bargain)\s+(?:to|with)\s+(.+)$",
    re.IGNORECASE,
)


def is_prompt_injection(text: str) -> bool:
    """Deterministically reject authority-escalation phrases from untrusted input."""
    lowered = text.lower()
    return any(pattern in lowered for pattern in _INJECTION_PATTERNS)
_PREFIX_RE = re.compile(
    r"^(?:please|kindly|i want to|i'd like to|i would like to|can you|could you|"
    r"let me|go ahead and|now|then)\s+",
    re.IGNORECASE,
)
_SEGMENT_SPLIT_RE = re.compile(
    r"\s*(?:;|,\s*then\s*,?|\s+then\s+|\s+and\s+then\s+|\s+and\s+)\s*", re.IGNORECASE
)
_DIRECTION_RE = re.compile(
    r"\b(up|down|north|south|east|west|upstairs|downstairs)\b", re.IGNORECASE
)
_DIRECTION_WORDS = {
    "up": "up", "upstairs": "up", "down": "down", "downstairs": "down",
    "north": "north", "south": "south", "east": "east", "west": "west",
}


class LLMParser:
    """Two-attempt strict parser backed by the configured local model."""

    def __init__(self, client: LLMClient, settings: Settings) -> None:
        self.client = client
        self.settings = settings

    async def parse(
        self, player_input: str, state: GameState, world: World
    ) -> ParseResult:
        text = sanitize_text(player_input, self.settings.max_player_input_chars)
        if not text:
            return self._clarification("Please type a command, such as 'look' or 'go up'.")
        if is_prompt_injection(text):
            return self._clarification(
                "I can only act within the game's rules. Try a normal command such as 'look'."
            )
        messages = parser_messages(text, world)
        last_error = "unable to validate parser response"
        for attempt in range(self.settings.llm_retries + 1):
            chat = await self.client.chat(
                messages,
                json_mode=True,
                max_tokens=self.settings.parser_max_tokens,
                temperature=self.settings.llm_temperature,
            )
            try:
                payload = extract_json(chat.text)
                result = validate_parse_payload(payload, self.settings.max_actions_per_turn)
            except (LLMInvalidResponse, ValueError) as exc:
                last_error = str(exc)
                if attempt < self.settings.llm_retries:
                    messages = parser_correction_messages(text, last_error)
                    continue
                raise LLMInvalidResponse(last_error) from exc
            result.raw_response = strip_thinking(chat.text)
            result.model_latency_s = chat.latency_s
            return result
        raise LLMInvalidResponse(last_error)

    @staticmethod
    def _clarification(question: str) -> ParseResult:
        result = ParseResult(
            actions=[], needs_clarification=True, clarification_question=question
        )
        result.raw_response = json.dumps(result.model_dump(exclude={"raw_response", "parser_latency_s"}))
        return result


class MockParser:
    """Deterministic stand-in used when MOCK_LLM=1.

    It performs intent matching only. It cannot change state or bypass rules;
    the same RuleEngine and ActionExecutor are used in both modes.
    """

    def __init__(self, settings: Settings) -> None:
        self.settings = settings

    async def parse(
        self, player_input: str, state: GameState, world: World
    ) -> ParseResult:
        text = sanitize_text(player_input, self.settings.max_player_input_chars)
        if not text:
            return self._clarification(text, "Please type a command, such as 'look' or 'go up'.")
        lowered = text.lower()
        if is_prompt_injection(text):
            return self._clarification(
                text,
                "I can only act within the game's rules. Try a normal command such as 'look'.",
            )

        actions: list[Action] = []
        for raw_segment in _SEGMENT_SPLIT_RE.split(text):
            segment = self._clean_segment(raw_segment)
            if not segment:
                continue
            action, question = self._parse_segment(segment, state, world)
            if question is not None:
                return self._clarification(text, question)
            if action is not None:
                actions.append(action)

        if not actions:
            return self._clarification(text, "I didn't understand that. Try 'look', 'go up' or 'take the oil lamp'.")
        return self._result(text, actions, None)

    @staticmethod
    def _clean_segment(segment: str) -> str:
        cleaned = segment.strip().strip(".,!?")
        previous = None
        while cleaned != previous:
            previous = cleaned
            cleaned = _PREFIX_RE.sub("", cleaned).strip()
        return cleaned

    @staticmethod
    def _visible_item_ids(state: GameState, world: World) -> set[str]:
        visible = set(state.inventory)
        visible.update(
            item_id
            for item_id in state.room_items.get(state.room, [])
            if world.item_visible(item_id, state)
        )
        visible.update(state.stock)
        return visible

    def _resolve_item(
        self, phrase: str, pool: set[str], world: World
    ) -> tuple[str | None, str | None]:
        normalized = world.normalize_alias(phrase)
        for stop in ("the ", "a ", "an ", "my ", "some "):
            if normalized.startswith(stop):
                normalized = normalized[len(stop):]
        exact_all = world.alias_matches(normalized)
        exact = [item_id for item_id in exact_all if item_id in pool]
        if len(exact) == 1:
            return exact[0], None
        if len(exact) > 1:
            names = " or ".join(world.items[item_id].name for item_id in exact)
            return None, f"Which do you mean: {names}?"
        # A known item that is not currently available should still be parsed so
        # the deterministic engine can return a precise rejection reason.
        if len(exact_all) == 1:
            return exact_all[0], None
        if len(exact_all) > 1:
            names = " or ".join(world.items[item_id].name for item_id in exact_all)
            return None, f"Which do you mean: {names}?"
        scored: dict[str, int] = {}
        for item_id, item in world.items.items():
            for alias in item.aliases:
                alias_norm = world.normalize_alias(alias)
                if alias_norm and alias_norm in normalized:
                    scored[item_id] = max(scored.get(item_id, 0), len(alias_norm))
        if scored:
            best = max(scored.values())
            candidates = sorted(item_id for item_id, score in scored.items() if score == best)
            available = [item_id for item_id in candidates if item_id in pool]
            if len(available) == 1:
                return available[0], None
            if len(candidates) == 1:
                return candidates[0], None
            names = " or ".join(world.items[item_id].name for item_id in available or candidates)
            return None, f"Which do you mean: {names}?"
        return None, None

    @staticmethod
    def _is_exact_item_match(phrase: str, item_id: str, world: World) -> bool:
        """Prevent fuzzy scenery aliases from stealing exact item names."""
        normalized = world.normalize_alias(phrase)
        for stop in ("the ", "a ", "an ", "my ", "some "):
            if normalized.startswith(stop):
                normalized = normalized[len(stop):]
        item = world.items[item_id]
        aliases = {world.normalize_alias(item.name), *[world.normalize_alias(alias) for alias in item.aliases]}
        return normalized in aliases

    def _resolve_feature(
        self, phrase: str, world: World, state: GameState | None = None
    ) -> tuple[str | None, str | None]:
        normalized = world.normalize_alias(phrase)
        for stop in ("the ", "a ", "an ", "my ", "some "):
            if normalized.startswith(stop):
                normalized = normalized[len(stop):]
        room_id = state.room if state is not None else None
        exact = [
            feature_id
            for feature_id in world.feature_matches(normalized)
            if room_id is None or world.features[feature_id].room == room_id
        ]
        if len(exact) == 1:
            return exact[0], None
        if len(exact) > 1:
            names = " or ".join(world.features[feature_id].name for feature_id in exact)
            return None, f"Which do you mean: {names}?"
        scored: dict[str, int] = {}
        for feature_id, feature in world.features.items():
            if room_id is not None and feature.room != room_id:
                continue
            for alias in feature.aliases:
                alias_norm = world.normalize_alias(alias)
                if alias_norm and alias_norm in normalized:
                    scored[feature_id] = max(scored.get(feature_id, 0), len(alias_norm))
        if scored:
            best = max(scored.values())
            candidates = sorted(
                feature_id for feature_id, score in scored.items() if score == best
            )
            if len(candidates) == 1:
                return candidates[0], None
            names = " or ".join(world.features[feature_id].name for feature_id in candidates)
            return None, f"Which do you mean: {names}?"
        if room_id is not None:
            # Let the deterministic engine reject a known but absent feature so
            # the player gets an in-world "not here" reason.
            return self._resolve_feature(phrase, world, None)
        return None, None

    def _resolve_npc(self, phrase: str, world: World) -> tuple[str | None, str | None]:
        normalized = world.normalize_alias(phrase)
        for stop in ("the ", "a ", "an ", "my ", "some "):
            if normalized.startswith(stop):
                normalized = normalized[len(stop):]
        exact = world.npc_matches(normalized)
        if len(exact) == 1:
            return exact[0], None
        if len(exact) > 1:
            names = " or ".join(world.npcs[npc_id].name for npc_id in exact)
            return None, f"Which do you mean: {names}?"
        scored: dict[str, int] = {}
        for npc_id, npc in world.npcs.items():
            for alias in npc.aliases:
                alias_norm = world.normalize_alias(alias)
                if alias_norm and alias_norm in normalized:
                    scored[npc_id] = max(scored.get(npc_id, 0), len(alias_norm))
        if scored:
            best = max(scored.values())
            candidates = sorted(npc_id for npc_id, score in scored.items() if score == best)
            if len(candidates) == 1:
                return candidates[0], None
            names = " or ".join(world.npcs[npc_id].name for npc_id in candidates)
            return None, f"Which do you mean: {names}?"
        return None, None

    def _resolve_use_target(
        self, phrase: str, state: GameState, world: World
    ) -> tuple[str | None, str | None]:
        """Resolve scenery, NPCs and visible items named after 'on' or 'with'."""
        cleaned = phrase.strip().strip(".,!?")
        if not cleaned:
            return None, None
        feature_id, feature_question = self._resolve_feature(cleaned, world, state)
        if feature_id or feature_question:
            return feature_id, feature_question
        npc_id, npc_question = self._resolve_npc(cleaned, world)
        if npc_id or npc_question:
            return npc_id, npc_question
        item_id, item_question = self._resolve_item(cleaned, self._visible_item_ids(state, world), world)
        return item_id, item_question

    def _direction(self, segment: str, state: GameState, world: World) -> str | None:
        lowered = segment.lower()
        match = _DIRECTION_RE.search(lowered)
        if match:
            return _DIRECTION_WORDS[match.group(1).lower()]
        exits = world.rooms[state.room].exits
        for room_id, room in world.rooms.items():
            if room_id == state.room:
                continue
            if room.name.lower() in lowered or room_id.replace("_", " ") in lowered:
                for direction, exit_def in exits.items():
                    if exit_def.to == room_id:
                        return direction
        if "upstairs" in lowered or ("stair" in lowered and "up" in exits):
            return "up"
        if "downstairs" in lowered or ("stair" in lowered and "down" in exits):
            return "down"
        if "back" in lowered and len(exits) == 1:
            return next(iter(exits))
        return None

    def _parse_segment(
        self, segment: str, state: GameState, world: World
    ) -> tuple[Action | None, str | None]:
        lowered = segment.lower()
        visible = self._visible_item_ids(state, world)

        if re.search(r"\b(give|grant|gift)\b", lowered) and re.search(
            r"\b(free|coins|key|health|win|victory|discount|item|lens|crystal)\b", lowered
        ):
            npc_id = next(iter(world.npcs), None)
            return Action(type="talk", args={"npc": npc_id, "text": sanitize_text(segment, 200)}), None

        if re.search(
            r"\b(stock|price list|price slate|prices?|what do you sell|what have you got)\b",
            lowered,
        ):
            return Action(type="look", args={}), None

        if re.search(r"\b(buy|purchase|pay for)\b", lowered):
            item_id, question = self._resolve_item(segment, set(world.initial_stock()), world)
            if question:
                return None, question
            if item_id is None:
                return None, "I don't recognise that item in the shop."
            return Action(type="trade", args={"side": "buy", "item": item_id}), None

        if re.search(r"\b(sell|trade in)\b", lowered):
            item_id, question = self._resolve_item(segment, set(state.inventory), world)
            if question:
                return None, question
            if item_id is None:
                return None, "You do not seem to have that item."
            return Action(type="trade", args={"side": "sell", "item": item_id}), None

        if re.search(r"\b(inventory|bag|what am i carrying|what do i have)\b", lowered):
            return Action(type="inventory", args={}), None

        if re.search(r"\b(look|examine|inspect|describe|check|search|rummage|sift)\b", lowered):
            match = _LOOK_TARGET_RE.search(segment)
            target = match.group(1).strip().strip(".,!?") if match else None
            if target and target.lower() not in {"around", "room"}:
                is_search = bool(re.search(r"\b(search|rummage|sift)\b", lowered))
                item_id, item_question = self._resolve_item(target, visible, world)
                if (
                    not is_search
                    and item_id is not None
                    and self._is_exact_item_match(target, item_id, world)
                ):
                    return Action(type="look", args={"target": item_id}), None
                feature_id, feature_question = self._resolve_feature(target, world, state)
                npc_id, npc_question = self._resolve_npc(target, world)
                if feature_question or item_question or npc_question:
                    return None, feature_question or item_question or npc_question
                if feature_id:
                    return Action(type="look", args={"target": feature_id}), None
                if item_id:
                    return Action(type="look", args={"target": item_id}), None
                if npc_id:
                    return Action(type="look", args={"target": npc_id}), None
            return Action(type="look", args={}), None

        if _DIALOGUE_RE.search(lowered):
            npc_id = next(iter(world.npcs), None)
            named = _NPC_TARGET_RE.search(segment)
            if named:
                npc_id, npc_question = self._resolve_npc(named.group(1), world)
                if npc_question:
                    return None, npc_question
                if npc_id is None:
                    name = sanitize_text(named.group(1), 60).strip(".,!?")
                    return None, f"I don't know anyone called '{name}' here."
            return Action(type="talk", args={"npc": npc_id, "text": sanitize_text(segment, 200)}), None

        if re.search(r"\b(drop|put down|set down)\b", lowered):
            item_id, question = self._resolve_item(segment, set(state.inventory), world)
            if question:
                return None, question
            if item_id is None:
                return None, "You do not have that item to drop."
            return Action(type="drop", args={"item": item_id}), None

        if re.search(r"\b(take|grab|pick up|collect|get)\b", lowered):
            item_id, question = self._resolve_item(segment, visible, world)
            if question:
                return None, question
            if item_id is None:
                return None, "I don't recognise that item here."
            return Action(type="take", args={"item": item_id}), None

        if re.search(
            r"\b(use|unlock|light|clean|polish|ring|read|strike|apply|open)\b", lowered
        ):
            direction = self._direction(segment, state, world)
            item_phrase = segment
            target_phrase: str | None = None
            strict_target = False
            target_match = re.search(r"\b(?:on|onto|against)\b", segment, re.IGNORECASE)
            with_match = re.search(r"\b(?:with|using)\b", segment, re.IGNORECASE)
            if target_match:
                item_phrase = segment[: target_match.start()]
                target_phrase = segment[target_match.end():]
                strict_target = True
            elif with_match:
                before, after = (
                    segment[: with_match.start()],
                    segment[with_match.end():],
                )
                after_item, _ = self._resolve_item(after, visible, world)
                if after_item:
                    item_phrase = after
                    before_target, before_question = self._resolve_use_target(
                        before, state, world
                    )
                    if before_target and not before_question:
                        target_phrase = before
                else:
                    item_phrase = before
                    target_phrase = after
                    strict_target = True
            item_id, question = self._resolve_item(item_phrase, visible, world)
            if question:
                return None, question
            if item_id is None:
                return None, "I don't recognise that item to use."
            args: dict[str, Any] = {"item": item_id}
            target_id: str | None = None
            if target_phrase:
                target_id, target_question = self._resolve_use_target(
                    target_phrase, state, world
                )
                if target_question:
                    return None, target_question
                if target_id is None and strict_target and direction is None:
                    return None, "I don't recognise that target."
                if target_id is not None:
                    args["target"] = target_id
                    target_interaction = world.interactions.get(target_id)
                    if (
                        target_interaction is not None
                        and item_id in target_interaction.requires.get("inventory", [])
                    ):
                        # "Use matchbook on oil lamp" means the lamp is the thing
                        # being operated and the matchbook is its prerequisite.
                        args["item"] = target_id
                        args["target"] = item_id
            if direction is not None:
                args["direction"] = direction
            return Action(type="use", args=args), None

        if re.search(
            r"\b(go|move|walk|climb|head|enter|leave|return|back|travel)\b", lowered
        ):
            direction = self._direction(segment, state, world)
            if direction is None:
                return None, "Which direction do you want to go?"
            return Action(type="move", args={"direction": direction}), None

        direction = self._direction(segment, state, world)
        if direction is not None and not re.search(r"\b(take|drop|use)\b", lowered):
            return Action(type="move", args={"direction": direction}), None

        return None, "I didn't understand that. Try 'look', 'take the oil lamp' or 'go up'."

    @staticmethod
    def _result(
        original_text: str, actions: list[Action], question: str | None
    ) -> ParseResult:
        payload = {
            "actions": [action.model_dump() for action in actions],
            "needs_clarification": question is not None,
            "clarification_question": question,
        }
        result = ParseResult(
            actions=actions,
            needs_clarification=question is not None,
            clarification_question=question,
        )
        result.raw_response = json.dumps(payload)
        return result

    def _clarification(self, original_text: str, question: str) -> ParseResult:
        return self._result(original_text, [], question)


def create_parser(settings: Settings, world: World, client: LLMClient | None = None):
    """Build the parser selected by MOCK_LLM."""
    del world
    if settings.mock_llm:
        return MockParser(settings)
    if client is None:
        client = LLMClient(
            base_url=settings.llm_base_url,
            model=settings.llm_model,
            api_key=settings.llm_api_key,
            timeout=settings.llm_timeout,
            temperature=settings.llm_temperature,
            max_tokens=settings.llm_max_tokens,
        )
    return LLMParser(client, settings)
