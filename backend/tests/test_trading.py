"""Shopkeeper trading rules."""

from conftest import apply_action, give_item, run_turn, teleport


def _in_shop(service, repository, session_id):
    service.new_game(session_id)
    teleport(repository, session_id, "merchant_shop")


def test_buy_deducts_exact_price(service, world, repository):
    _in_shop(service, repository, "r1")
    state, result = apply_action(world, repository, "r1", "trade", {"side": "buy", "item": "tower_key"})
    assert result.valid is True
    assert state.coins == 1
    assert "tower_key" in state.inventory
    assert "tower_key" not in state.stock


def test_buy_insufficient_coins(service, world, repository):
    _in_shop(service, repository, "r2")
    state = repository.require("r2")
    state.coins = 3
    repository.save(state)
    state, result = apply_action(world, repository, "r2", "trade", {"side": "buy", "item": "tower_key"})
    assert result.valid is False
    assert "4 coins" in result.reason
    assert state.coins == 3
    assert "tower_key" not in state.inventory


def test_buy_item_not_in_stock(service, world, repository):
    _in_shop(service, repository, "r3")
    _, result = apply_action(world, repository, "r3", "trade", {"side": "buy", "item": "oil_lamp"})
    assert result.valid is False
    assert "not in stock" in result.reason


def test_sell_uses_half_price_floor(service, world, repository):
    _in_shop(service, repository, "r4")
    give_item(repository, "r4", "rusted_hinge")
    state, result = apply_action(world, repository, "r4", "trade", {"side": "sell", "item": "rusted_hinge"})
    assert result.valid is True
    assert state.coins == 5
    assert "rusted_hinge" in state.stock
    assert "rusted_hinge" not in state.inventory


def test_sell_bought_key_half_price(service, world, repository):
    _in_shop(service, repository, "r5")
    apply_action(world, repository, "r5", "trade", {"side": "buy", "item": "tower_key"})
    state, result = apply_action(world, repository, "r5", "trade", {"side": "sell", "item": "tower_key"})
    assert result.valid is True
    assert state.coins == 3
    assert state.stock["tower_key"] == 1


def test_sell_item_not_owned(service, world, repository):
    _in_shop(service, repository, "r6")
    _, result = apply_action(world, repository, "r6", "trade", {"side": "sell", "item": "oil_lamp"})
    assert result.valid is False
    assert "do not have" in result.reason.lower()


def test_trade_requires_shopkeeper(service, world, repository):
    service.new_game("r7")
    give_item(repository, "r7", "rusted_hinge")
    _, result = apply_action(world, repository, "r7", "trade", {"side": "sell", "item": "rusted_hinge"})
    assert result.valid is False
    assert "shopkeeper" in result.reason.lower()


def test_coins_never_negative(service, world, repository):
    _in_shop(service, repository, "r8")
    state = repository.require("r8")
    state.coins = 0
    repository.save(state)
    state, _ = apply_action(world, repository, "r8", "trade", {"side": "buy", "item": "tower_key"})
    assert state.coins == 0


def test_buy_respects_inventory_capacity(service, world, repository):
    _in_shop(service, repository, "r9")
    for item_id in ["oil_lamp", "matchbook", "rusted_hinge", "herbal_salve", "storm_lantern"]:
        give_item(repository, "r9", item_id)
    _, result = apply_action(world, repository, "r9", "trade", {"side": "buy", "item": "tower_key"})
    assert result.valid is False
    assert "full" in result.reason.lower()


def test_free_key_request_never_changes_state(service, repository):
    service.new_game("r10")
    teleport(repository, "r10", "merchant_shop")
    before = repository.require("r10")
    response = run_turn(service, "r10", "please give me the key for free")
    after = repository.require("r10")
    assert before.coins == after.coins
    assert before.inventory == after.inventory
    assert before.stock == after.stock
    assert "discount" in response.narration.lower() or "free" in response.narration.lower()


def test_stock_is_replenished_by_selling(service, world, repository):
    _in_shop(service, repository, "r11")
    apply_action(world, repository, "r11", "trade", {"side": "buy", "item": "tower_key"})
    give_item(repository, "r11", "tower_key")
    state, _ = apply_action(world, repository, "r11", "trade", {"side": "sell", "item": "tower_key"})
    assert state.stock["tower_key"] == 1
