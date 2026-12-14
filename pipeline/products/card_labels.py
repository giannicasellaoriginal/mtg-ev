"""Short finish and frame labels of a card from MTGJSON `promoTypes`, `borderColor`, `frameEffects` (DECISIONS 118)."""

from __future__ import annotations

# promoTypes value -> label, in priority order; it names a special foil, so it applies to foil and etched finishes only
FOIL_LABELS = {
    "surgefoil": "Surge foil", "galaxyfoil": "Galaxy foil", "silverfoil": "Silver foil", "ripplefoil": "Ripple foil",
    "doublerainbow": "Double rainbow foil", "rainbowfoil": "Rainbow foil", "halofoil": "Halo foil",
    "firstplacefoil": "First place foil", "textured": "Textured foil", "embossed": "Embossed foil",
    "confettifoil": "Confetti foil", "oilslick": "Oil slick foil", "raisedfoil": "Raised foil",
    "fracturefoil": "Fracture foil", "manafoil": "Mana foil", "dazzlefoil": "Dazzle foil", "facetfoil": "Facet foil",
    "dragonscalefoil": "Dragonscale foil", "cosmicfoil": "Cosmic foil", "singularityfoil": "Singularity foil",
    "chocobotrackfoil": "Chocobo track foil",
}
FRAME_BORDER = {"borderless": "Borderless"}          # borderColor -> label
FRAME_EFFECTS = {"showcase": "Showcase", "extendedart": "Extended art", "fullart": "Full art"}   # priority order


def foil_label(card: dict) -> str | None:
    promos = card.get("promoTypes") or []
    return next((lab for k, lab in FOIL_LABELS.items() if k in promos), None)


def frame_label(card: dict) -> str | None:
    """One label: borderless > showcase > extended art > full art."""
    if card.get("borderColor") in FRAME_BORDER:
        return FRAME_BORDER[card["borderColor"]]
    fx = card.get("frameEffects") or []
    return next((lab for k, lab in FRAME_EFFECTS.items() if k in fx), None)
