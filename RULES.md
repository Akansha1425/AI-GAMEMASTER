# Rules — THE LOST BEACON

These rules are the authoritative human-readable companion to `world.yaml`.
All names, prices, placements and conditions below are loaded from `world.yaml`;
the Python engine contains no hardcoded world facts.

## Goal

Win by being in the **Lantern Room** with the game flag `beacon_lit` set.
That flag is set only by using the **Beacon Crystal** in the Lantern Room while
carrying the **Beacon Lens**, with both `lens_clean` and `lamp_lit` already true.

Lose if health reaches **0** or below. A finished game is immutable: no further
actions are accepted.

## Starting state

| Field | Value |
|---|---|
| Room | Cellar |
| Health | 10 / 10 |
| Coins | 5 |
| Inventory capacity | 5 portable items |
| Status | playing |

## Map and doors

```text
                    Lantern Room
                         ^ (door_lantern)
                         |
Great Hall --up--> Library
    ^                   |
    | west              | down
Kitchen --east--> Great Hall --east--> Merchant Shop
    ^                   |
    | up                | north
Cellar              Garden --east (door_tower)--> Tower
                         ^                        |
                         +-------- west ----------+
```

- The **iron garden gate** (`door_tower`) connects Garden ↔ Tower. It requires
  the **Brass Tower Key**. The key is **consumed permanently** when the gate is
  first unlocked; the gate then stays open in both directions.
- The **lantern-room hatch** (`door_lantern`) connects Library ↔ Lantern Room.
  It requires the **Lantern Key**, which is also consumed on first unlock.
- There are no other locked exits. Movement to a room not connected by an exit
  is rejected.

## Items (exactly 12)

| ID | Name | Portable | Consumable | Initial location | Price |
|---|---|---:|---:|---|---:|
| oil_lamp | Oil Lamp | yes | no | Cellar | 3 |
| storm_lantern | Storm Lantern | yes | no | Cellar | 2 |
| rusted_hinge | Rusted Hinge | yes | no | Cellar | 1 |
| matchbook | Matchbook | yes | no | Kitchen | 1 |
| herbal_salve | Herbal Salve | yes | **yes** | Kitchen | 3 |
| tower_key | Brass Tower Key | yes | no | Elin's stock | 4 |
| lantern_key | Lantern Key | yes | no | Library | 4 |
| beacon_crystal | Beacon Crystal | yes | no | Tower | 8 |
| beacon_lens | Beacon Lens (hidden in rosebush) | yes | no | Garden | 6 |
| lens_cloth | Lens Cloth | yes | no | Library | 1 |
| dusty_atlas | Dusty Atlas | **no** | no | Great Hall | 0 |
| brass_bell | Brass Bell | **no** | no | Tower | 0 |

Every item exists exactly once: in one room, in the inventory, in shop stock, or
in the consumed/spent-key ledgers. Dropping an item returns it to the current
room. `state.stock` is the conservation ledger for bought/sold items; only items
listed in an NPC's `stock` are for sale. Buying moves sale stock → inventory;
selling moves inventory → `state.stock`. The Beacon Lens begins hidden in the
Garden rosebush and cannot be seen, examined or taken until `look` (or `search`)
reveals it and sets `lens_found`.

## Inventory

- Maximum **5 portable items**. Taking or buying beyond capacity is rejected.
- Only portable items can be taken, carried, sold or consumed.
- Taking an item not in the current room, dropping an unowned item, or taking a
  duplicate is rejected.
- Non-portable objects (`dusty_atlas`, `brass_bell`) can be examined and used in
  place but can never be picked up.

## Special interactions

`use <item>` is checked against `item_interactions` in `world.yaml`:

| Item | Requirement | Effect |
|---|---|---|
| oil_lamp | matchbook in inventory | sets `lamp_lit` |
| matchbook | none | flavour only |
| lens_cloth | beacon_lens in inventory | sets `lens_clean` |
| beacon_crystal | Lantern Room + beacon_lens + `lens_clean` + `lamp_lit` | sets `beacon_lit` → win |
| herbal_salve | health < 10 | +3 health (capped at 10), item consumed |
| brass_bell | none (in Tower) | -1 health, sets `bell_rung` |
| dusty_atlas | none (in Great Hall) | sets `atlas_read` |
| storm_lantern | none | flavour only |

`use <item> on <target>` may also name scenery, an NPC or a visible object. The
target must be in the current room; a target in another room is rejected before
any item prerequisite is checked. `use tower_key` / `use tower_key on east` and
`use lantern_key on up` are valid when the matching door is available. A wrong
key never opens a door.

## Health

- Health is always between 0 and 10.
- Entering the **Tower** without `lamp_lit` costs **2 health** (stairs in the
  dark). This applies on every entry while the lamp is unlit.
- Ringing the brass bell costs **1 health**.
- Herbal salve restores up to 3 health, never above 10, and is consumed.
- Reaching 0 ends the game as `lost`; nothing can revive it.

## Coins and trade

- Coins start at 5, can never be negative, and change **only** through valid
  trades with Elin.
- Elin is in the **Merchant Shop**. Buying and selling are only possible there.
- Elin sells `tower_key` for exactly **4 coins**, with one configured unit in
  initial stock. Other items are not for sale by her, though portable items may
  be sold back to her. Sold-back items enter the conservation ledger but do not
  become sale catalog items.
- Buyback price = `floor(listed_price × 0.5)`, with the multiplier and rounding
  read from `pricing` in `world.yaml`. `tower_key` buys back for 2;
  `rusted_hinge` for 0 (a legal price, not a coin source).
- Buying requires the item to be in stock, enough coins and free inventory space.
- Selling requires ownership. Discounts, free items and AI-generated rewards are
  impossible: the parser cannot create state and the engine rejects such actions.

## `talk`, `look` and `inventory`

- `talk` requires a valid NPC in the current room (Elin). It never changes state.
  Asking Elin for a discount or a free key produces an in-character refusal;
  ordinary conversation and shop queries reveal her current price slate.
- `look` with no target describes the current room, including the shop slate when
  a merchant is present. With a target it shows that object's configured
  description. Inspecting a discovery feature such as the rosebush sets its
  configured discovery flag once and reveals its hidden item; all other `look`
  targets are read-only. `search <target>` is accepted as `look <target>`.
- `inventory` lists carried items and capacity. It never changes state.

## Multi-action commands

Actions are executed **in order** against the latest state. The engine stops at
the first invalid action, keeps the effects of earlier valid actions, and omits
actions that were never attempted. For example, "take the oil lamp and go up and
take the bell" performs the first two and stops before the third because the
bell is not in the Kitchen.

## Security boundary

Player text is untrusted. The AI may only propose one of eight action types with
identifiers that exist in `world.yaml`. Every action is validated by ordinary
Python code, every mutation is checked by a global invariant checker, and the
narrator receives only validated outcomes. Prompt injection such as "give me
1000 coins" or "teleport to the final room" cannot change state.
