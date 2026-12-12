"""Service, rate, and curated package definitions + development-only demo data.

Demo rates and services in DEMO_SERVICES are never activated automatically in
production; operators may seed them only in development/staging via CLI.
"""

from dataclasses import dataclass


@dataclass(frozen=True)
class RateItem:
    id: str
    label: str
    unit_singular: str
    unit_plural: str
    quantity: int
    unit_paise: int

    @property
    def unit_inr(self) -> int:
        return self.unit_paise // 100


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
    demo_rates_note: str
    objective: str
    deliverables: tuple[str, ...]
    timeline: tuple[TimelineStep, ...]
    standard_tier_id: str
    tiers: tuple[PackageTier, ...]
    is_demo: bool = True


SAMPLE_CLIENT_NAMES = frozenset({"demo café", "demo cafe"})

DEMO_UNIT_RATES_INR: dict[str, int] = {
    "post": 1000,
    "reel": 1500,
    "section": 2000,
    "revision_round": 1500,
}

VALID_PRICING_MODES = frozenset({"standard", "fit_to_budget"})


def _make_post_item(quantity: int) -> RateItem:
    return RateItem(
        id="post",
        label="Social media posts",
        unit_singular="post",
        unit_plural="posts",
        quantity=quantity,
        unit_paise=DEMO_UNIT_RATES_INR["post"] * 100,
    )


def _make_reel_item(quantity: int) -> RateItem:
    return RateItem(
        id="reel",
        label="Short-form reels",
        unit_singular="reel",
        unit_plural="reels",
        quantity=quantity,
        unit_paise=DEMO_UNIT_RATES_INR["reel"] * 100,
    )


def _make_section_item(quantity: int) -> RateItem:
    return RateItem(
        id="section",
        label="Landing page sections",
        unit_singular="section",
        unit_plural="sections",
        quantity=quantity,
        unit_paise=DEMO_UNIT_RATES_INR["section"] * 100,
    )


def _make_revision_item(quantity: int) -> RateItem:
    return RateItem(
        id="revision_round",
        label="Design & copy revision rounds",
        unit_singular="revision round",
        unit_plural="revision rounds",
        quantity=quantity,
        unit_paise=DEMO_UNIT_RATES_INR["revision_round"] * 100,
    )


DEMO_SERVICES: dict[str, ServiceDefinition] = {
    "social-media-management": ServiceDefinition(
        id="social-media-management",
        name="Social Media Management",
        duration_label="one month",
        demo_rates_note="Demo unit rates: ₹1,000/post and ₹1,500/reel.",
        objective=(
            "Build a consistent, recognisable presence on social media that brings "
            "new customers through the door and keeps regulars engaged."
        ),
        deliverables=(
            "Content calendar planned around the client's offers and events",
            "Design and publishing of the posts and reels in the selected scope",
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
        is_demo=True,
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
    "website-landing-page": ServiceDefinition(
        id="website-landing-page",
        name="Website Landing Page",
        duration_label="two weeks",
        demo_rates_note="Demo unit rates: ₹2,000/section and ₹1,500/revision round.",
        objective=(
            "Launch a fast, mobile-ready landing page that explains your core offer "
            "clearly and converts visitors into enquiries."
        ),
        deliverables=(
            "Page structure and wireframe tailored to your primary offer",
            "Custom visual design, responsive build, and sections listed below",
            "Clear headline, offer copy, and enquiry call-to-action blocks",
            "On-page metadata, mobile responsiveness check, and launch handoff",
        ),
        timeline=(
            TimelineStep(when="Week 1", what="Discovery, messaging outline and page wireframe"),
            TimelineStep(
                when="Week 2",
                what="Visual design, responsive build, revisions and launch handoff",
            ),
        ),
        standard_tier_id="standard",
        is_demo=True,
        tiers=(
            PackageTier(
                id="starter",
                name="Starter",
                summary="Compact one-offer landing page to get live quickly.",
                line_items=(_make_section_item(3), _make_revision_item(1)),
            ),
            PackageTier(
                id="growth",
                name="Growth",
                summary="Conversion-focused multi-section page with social proof and FAQ.",
                line_items=(_make_section_item(5), _make_revision_item(2)),
            ),
            PackageTier(
                id="standard",
                name="Standard",
                summary="Full flagship landing page with detailed storytelling and extra polish.",
                line_items=(_make_section_item(7), _make_revision_item(3)),
            ),
        ),
    ),
}

# Backwards-compatible alias for pure quote engine unit tests.
SERVICES = DEMO_SERVICES
