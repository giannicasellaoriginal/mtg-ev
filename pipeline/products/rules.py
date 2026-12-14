"""rules.json (docs/product-schema.md): every threshold the site explains and every published code with its plain-English
label, built from the module constants at write time, so the site reads them and never restates them.
Threshold names are `<module>.<CONSTANT>`, as in measure.py's `--set`."""

from __future__ import annotations

from . import groups
from . import montecarlo as mc
from . import price_sanity as S
from . import product as P
from . import spikes
from .model import CURRENCY, MARKETS

CONSTANTS = ((S, ("MIN_PRICE", "MAX_VALUE_PER_PRICE", "MAX_MARKET_RATIO", "MAX_LOW_PER_PRICE", "MIN_PARTS_SHARE",
                  "MAX_PARTS_RATIO", "MAX_PRICE_PER_VALUE", "MIN_MARKETS_APART")),
             (P, ("THRESHOLDS", "HIDE_SHARE", "Z_MAX", "SPIKE_NOTE_SHARE")),
             (spikes, ("AWAY_FROM_LOW", "AWAY_FROM_REF", "LOW_FLAG_SHARE", "SUPPORT_RATIO", "MIN_GAP")),
             (mc, ("N", "SEED")))


def thresholds() -> dict:
    return {f"{m.__name__.rsplit('.', 1)[-1]}.{n}": getattr(m, n) for m, names in CONSTANTS for n in names}


def codes() -> dict:
    """Group -> code -> {"label"} (short) and, for sealed-price codes, "why" (one sentence)."""
    hide = f"{P.HIDE_SHARE:.0%}"
    return {
        "not_used": {
            "price_under_1": {"label": "Not a real price", "why": f"The price is under {S.MIN_PRICE:g}, below any real "
                              f"price for a sealed product (most likely a placeholder listing)."},
            "price_far_below_value": {"label": "Not a real price", "why": f"The cards inside are worth "
                                      f"{S.MAX_VALUE_PER_PRICE:g} times the price or more: a product that cheap would "
                                      f"be bought and opened, so the price is stale or mislisted."},
            "markets_disagree": {"label": "Markets disagree", "why": f"Cardmarket's and TCGplayer's prices are more "
                                 f"than {S.MAX_MARKET_RATIO:g} times apart; we can't tell which is right, so neither "
                                 f"is used."},
            "no_offer": {"label": "No one selling it", "why": "No one is selling it on this market right now (no "
                         "current offer), so its price is not one you can buy at."},
            "price_below_parts": {"label": "Priced below its contents", "why": f"The price is under "
                                  f"{S.MIN_PARTS_SHARE:.0%} of what the sealed products inside cost, so it is most "
                                  f"likely the price of one part, or stale."},
        },
        "warning": {
            "illiquid": {"label": "No liquid market", "why": f"Nobody offers it near this price today (the cheapest "
                         f"offer is over {S.MAX_LOW_PER_PRICE:g}× the price), so it may not be a price you can buy "
                         f"at."},
        },
        "to_check": {
            "price_above_parts": {"label": "Priced above its contents", "why": f"The price is over "
                                  f"{S.MAX_PARTS_RATIO:g}× what its contents cost bought separately."},
            "price_far_above_value": {"label": "Priced far above its cards", "why": f"The price is over "
                                      f"{S.MAX_PRICE_PER_VALUE:g}× what its cards are worth."},
            "markets_apart": {"label": "Markets apart", "why": f"The two markets' prices are {S.MIN_MARKETS_APART:g}"
                              f"–{S.MAX_MARKET_RATIO:g} times apart."},
            "card_price_low": {"label": "Card prices far below their market", "why": f"Cards priced far below their "
                               f"own market's signals would add {spikes.LOW_FLAG_SHARE:.0%} or more to the value at the "
                               f"lowest of those signals; we keep the low prices, as we never raise one."},
        },
        "hidden_market": {
            "too_many_unpriced": {"label": f"too many cards without a price (over {hide} of the value estimated from "
                                           f"the other market, or of the expected cards unpriced)"},
        },
        "quarantine": {
            "too_many_unpriced": {"label": "too many cards without a price"},
            "cardcount_mismatch": {"label": "card count differs from the pack size MTGJSON states"},
            "nothing_to_value": {"label": "nothing inside that can be valued"},
            "z_check": {"label": "simulation and exact value disagree"},
            "invariant": {"label": "the data fails an internal consistency check"},
            "unresolved": {"label": "a part MTGJSON doesn't define yet"},
            "unsupported": {"label": "a structure our model can't value yet"},
            "digital_booster": {"label": "a digital-only booster"},
            "engine_error": {"label": "error in our valuation code"},
        },
        "skipped": {
            "online_product": {"label": "online products (MTGO redemptions), not paper"},
            "no_card_contents": {"label": "nothing inside holds cards (accessories, sleeves, dice…)"},
        },
        "notes": {
            "list_in_token_slot": {"label": "a card from The List can take the token slot"},
            "face_normalised": {"label": "a double-faced card listed by its other face is counted once"},
            "balance_colors": {"label": "colour balancing is not modelled"},
            "allow_duplicates": {"label": "a sheet allows duplicates"},
            "successive_draws": {"label": "cards drawn without duplicates from unequal weights"},
            "display_commander": {"label": "the display commander is counted as a card"},
            "equal_chances": {"label": "one of several contents, assumed equal chances"},
            "other": {"label": "accessories and other non-card items count 0"},
            "card_price_replaced": {"label": f"a card price far from its own market's signals was replaced (named "
                                             f"when worth ≥ {P.SPIKE_NOTE_SHARE:.0%} of the value)"},
            "card_price_kept_low": {"label": f"a card price far below its own market's signals was kept, not raised "
                                             f"(named when worth ≥ {P.SPIKE_NOTE_SHARE:.0%} of the value at the lowest "
                                             f"signal)"},
        },
    }


def doc() -> dict:
    return {"schema": P.SCHEMA, "thresholds": thresholds(), "codes": codes(),
            "groups": {g: {"label": label} for g, label in groups.LABELS.items()},
            "markets": {m: {"name": S.NAME[m], "currency": CURRENCY[m], "symbol": S.SYMBOL[m],
                            "measure": S.MEASURE[m], "price_basis": P.PRICE_BASIS[m]} for m in MARKETS}}
