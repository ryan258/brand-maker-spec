"""Phase definitions: registry mapping subcommands to prompts, artifact keys, and gates."""

from brand_workshop.prompts import GATE_PROMPT_FNS, SYSTEM_PROMPT_FNS

PHASE_REGISTRY = {
    "00-spark": {
        "id": "00-spark",
        "name": "Spark",
        "subcommand": "spark",
        "system_prompt_fn": SYSTEM_PROMPT_FNS["00-spark"],
        "gate_prompt_fn": GATE_PROMPT_FNS["00-spark"],
        "artifact_keys": ["spark_statement", "spark_type"],
        "opening_message": (
            "Welcome to the Spark phase. This is where your brand begins — not with a name "
            "or a logo, but with a tension.\n\n"
            "Tell me: what's on your mind? A frustration, an observation, a conviction, "
            "an aesthetic that doesn't exist yet, a collision of two worlds, or a person "
            "who doesn't have a brand that speaks to them?"
        ),
    },
    "01-discovery": {
        "id": "01-discovery",
        "name": "Discovery",
        "subcommand": "discovery",
        "system_prompt_fn": SYSTEM_PROMPT_FNS["01-discovery"],
        "gate_prompt_fn": GATE_PROMPT_FNS["01-discovery"],
        "artifact_keys": [
            "competitive_landscape",
            "audience_insights",
            "cultural_moment",
            "assumption_stress_test",
            "changed_assumptions",
        ],
        "opening_message": (
            "Welcome to Discovery. Before we build anything, we need to understand the landscape. "
            "Let me review your spark, and then we'll work through four lenses: category audit, "
            "audience immersion, cultural context, and tension mapping.\n\n"
            "Let's start with the competitive landscape. Who else operates in this space?"
        ),
    },
    "02-strategy": {
        "id": "02-strategy",
        "name": "Strategy",
        "subcommand": "strategy",
        "system_prompt_fn": SYSTEM_PROMPT_FNS["02-strategy"],
        "gate_prompt_fn": GATE_PROMPT_FNS["02-strategy"],
        "artifact_keys": [
            "positioning",
            "one_true_thing",
            "audience_bet",
            "category_play",
            "business_model_constraint",
            "strategy_brief",
        ],
        "opening_message": (
            "Welcome to Strategy — the decisions that make every other decision easier. "
            "We'll work through five core choices: positioning, the One True Thing, "
            "audience bet, category play, and business model constraint.\n\n"
            "Let's review your discovery findings and start with positioning. "
            "Where does this brand stand relative to competitors?"
        ),
    },
    "03-identity": {
        "id": "03-identity",
        "name": "Identity",
        "subcommand": "identity",
        "system_prompt_fn": SYSTEM_PROMPT_FNS["03-identity"],
        "gate_prompt_fn": GATE_PROMPT_FNS["03-identity"],
        "artifact_keys": [
            "brand_name",
            "name_alternatives",
            "color_system",
            "typography_direction",
            "photography_direction",
            "motion_sound_direction",
            "identity_brief",
        ],
        "opening_message": (
            "Welcome to Identity — making the strategy visible. Every visual and sensory "
            "choice we make here must trace back to the strategy brief.\n\n"
            "Let's start with naming. This is the first impression, the cultural signal. "
            "Tell me: what feelings or associations should the name evoke?"
        ),
    },
    "04-language": {
        "id": "04-language",
        "name": "Language",
        "subcommand": "language",
        "system_prompt_fn": SYSTEM_PROMPT_FNS["04-language"],
        "gate_prompt_fn": GATE_PROMPT_FNS["04-language"],
        "artifact_keys": [
            "voice_pillars",
            "vocabulary",
            "tone_spectrum",
            "writing_mechanics",
            "anti_patterns",
            "live_examples",
        ],
        "opening_message": (
            "Welcome to Language — how the brand speaks when nobody's watching the logo. "
            "We're going to build a voice system so complete that a stranger could write "
            "on-brand copy from it alone.\n\n"
            "Let's start by establishing voice pillars. What 3-4 words describe how this brand sounds?"
        ),
    },
    "05-expression": {
        "id": "05-expression",
        "name": "Expression",
        "subcommand": "expression",
        "system_prompt_fn": SYSTEM_PROMPT_FNS["05-expression"],
        "gate_prompt_fn": GATE_PROMPT_FNS["05-expression"],
        "artifact_keys": [
            "touchpoint_map",
            "critical_touchpoints",
            "campaign_vs_brand",
        ],
        "opening_message": (
            "Welcome to Expression — the brand in the world. We'll map every touchpoint "
            "where your brand meets its audience and design each one intentionally.\n\n"
            "Let's start with the discovery touchpoint — how does someone first encounter your brand?"
        ),
    },
    "06-system": {
        "id": "06-system",
        "name": "System",
        "subcommand": "system",
        "system_prompt_fn": SYSTEM_PROMPT_FNS["06-system"],
        "gate_prompt_fn": GATE_PROMPT_FNS["06-system"],
        "artifact_keys": [
            "design_system_outline",
            "content_system",
            "usage_rules",
            "partner_guidelines",
            "review_process",
            "brand_training",
        ],
        "opening_message": (
            "Welcome to System — making the brand scalable without making it generic. "
            "We'll build the infrastructure that lets other people produce on-brand work "
            "without reinventing the brand every time.\n\n"
            "Let's start with the design system. What needs to be codified, and what should stay flexible?"
        ),
    },
    "07-launch": {
        "id": "07-launch",
        "name": "Launch",
        "subcommand": "launch",
        "system_prompt_fn": SYSTEM_PROMPT_FNS["07-launch"],
        "gate_prompt_fn": GATE_PROMPT_FNS["07-launch"],
        "artifact_keys": [
            "known_for",
            "launch_type",
            "launch_channels",
            "first_audience",
            "strategic_omissions",
            "crisis_response_plan",
            "post_launch_90_days",
        ],
        "opening_message": (
            "Welcome to Launch — first impressions are made once. The brand has been building "
            "since Phase 00. Now it becomes public.\n\n"
            "The strategic question: what is the single thing this brand should be known for "
            "after launch? Not everything — one thing. Let's define that first."
        ),
    },
    "08-living-brand": {
        "id": "08-living-brand",
        "name": "Living Brand",
        "subcommand": "living-brand",
        "system_prompt_fn": SYSTEM_PROMPT_FNS["08-living-brand"],
        "gate_prompt_fn": GATE_PROMPT_FNS["08-living-brand"],
        "artifact_keys": [
            "health_indicators",
            "risk_register",
            "monitoring_plan",
            "refresh_vs_rebrand_criteria",
            "long_arc_statement",
        ],
        "opening_message": (
            "Welcome to Living Brand — the brand is never finished, only tended or neglected. "
            "We'll build the monitoring and maintenance system that keeps this brand healthy over time.\n\n"
            "Let's start by assessing brand health. How would you measure whether this brand is thriving?"
        ),
    },
}
