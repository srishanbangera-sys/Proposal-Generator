"""Local service, demo rate, and curated package catalogue for Auraa Proposal Generator.

NOTE: All rates and package tiers below are demo data for proposal previews
and PDF exports. Unit rates are fixed at ₹1,000/post and ₹1,500/reel and
converted to integer paise during quote calculation so preview and PDF
endpoints stay deterministic.
"""

from dataclasses import dataclass


@dataclass(frozen=True)
class RateItem:
    id: str
    label: str
    unit_singular: str
    unit_plural: str
    quantity: int
    unit_inr: int


@dataclass(frozen=True)
class PackageTier:
    id: str
    name: str
    summary: str
    line_items: tuple[RateItem, ...]


@dataclass(frozen=True)
class TimelineStep:
    when: str
    what: str


@dataclass(frozen=True)
class ServiceDefinition:
    id: str
    name: str
    duration_label: str
    objective: str
    deliverables: tuple[str, ...]
    timeline: tuple[TimelineStep, ...]
    standard_tier_id: str
    tiers: tuple[PackageTier, ...]


SAMPLE_CLIENT_NAMES = frozenset({"demo café", "demo cafe"})

DEMO_UNIT_RATES_INR: dict[str, int] = {
    "post": 1000,
    "reel": 1500,
}

VALID_PRICING_MODES = frozenset({"standard", "fit_to_budget"})


def _make_post_item(quantity: int) -> RateItem:
    return RateItem(
        id="post",
        label="Social media posts",
        unit_singular="post",
        unit_plural="posts",
        quantity=quantity,
        unit_inr=DEMO_UNIT_RATES_INR["post"],
    )


def _make_reel_item(quantity: int) -> RateItem:
    return RateItem(
        id="reel",
        label="Short-form reels",
        unit_singular="reel",
        unit_plural="reels",
        quantity=quantity,
        unit_inr=DEMO_UNIT_RATES_INR["reel"],
    )


SERVICES: dict[str, ServiceDefinition] = {
    "social-media-management": ServiceDefinition(
        id="social-media-management",
        name="Social Media Management",
        duration_label="one month",
        objective=(
            "Build a consistent, recognisable presence on social media that brings "
            "new customers through the door and keeps regulars engaged."
        ),
        deliverables=(
            "Content calendar planned around the client's offers and events",
            "Design and publishing of the posts and reels in the selected package",
            "Captions, hashtags and posting schedule",
            "Replies to comments and messages during business hours",
            "End-of-month performance summary",
        ),
        timeline=(
            TimelineStep(when="Week 1", what="Brand review, content calendar and approvals"),
            TimelineStep(when="Week 2", what="First batch of posts and reels goes live"),
            TimelineStep(
                when="Week 3",
                what="Second batch goes live; adjust based on early results",
            ),
            TimelineStep(when="Week 4", what="Final batch and performance summary"),
        ),
        standard_tier_id="standard",
        tiers=(
            PackageTier(
                id="starter",
                name="Starter",
                summary="Focused starter cadence to maintain a steady weekly presence.",
                line_items=(_make_post_item(4), _make_reel_item(2)),
            ),
            PackageTier(
                id="growth",
                name="Growth",
                summary="Balanced monthly mix for stronger reach and regular engagement.",
                line_items=(_make_post_item(6), _make_reel_item(2)),
            ),
            PackageTier(
                id="standard",
                name="Standard",
                summary="Full monthly campaign cadence with maximum post and reel output.",
                line_items=(_make_post_item(8), _make_reel_item(4)),
            ),
        ),
    ),
}
