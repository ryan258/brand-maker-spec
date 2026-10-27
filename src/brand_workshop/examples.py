"""Canned example brand — Rolling Fatties, a catnip brand — for `mkbrand init --auto`.
Fills in all 9 phases with realistic, on-theme, fully gate-passed artifacts so you
can see a complete brand and try `status`/`export`/`edit` instantly, with no API
calls or conversation required.
"""

from datetime import UTC, datetime

from brand_workshop.phases import PHASE_REGISTRY
from brand_workshop.state import PHASES, load_manifest, save_manifest, save_phase

PROJECT_NAME = "Rolling Fatties"

ARTIFACTS: dict[str, dict] = {
    "00-spark": {
        "spark_statement": (
            "I want to make a brand for cat owners who love cannabis culture — the ritual, "
            "the aesthetic, the unhurried ceremony of it — but feel like every catnip product "
            "on the market is a $4 gas-station tin with a cartoon cat on it, because nobody has "
            "ever treated giving your cat catnip with the same reverence as rolling one for yourself."
        ),
        "spark_type": "Collision",
    },
    "01-discovery": {
        "competitive_landscape": (
            "8 players mapped on premium-vs-accessible and playful-vs-serious axes. Most cluster "
            "hard in the bottom-left: cheap, novelty, gas-station-tin energy — Kitty Bliss, PurrLoin, "
            "MeowMint, Whisker Wellness. A couple sit top-right, treating catnip as 'wellness' with "
            "clinical, sterile branding (Calm Companion, The Nip Apothecary) — premium price, zero "
            "personality. Nobody occupies premium-and-playful: the white space is a brand that's "
            "expensive because it's well-made and well-designed, not because it's 'wellness.'"
        ),
        "audience_insights": (
            "The real audience isn't 'cat moms' — it's 25-40 year olds who already own a grinder, "
            "a rolling tray, and a mason jar for their own stash, and who see ritual and ceremony as "
            "part of their identity. They distrust anything that talks down to them ('fur baby', "
            "'pawsome') and wish a brand would just wink at the obvious joke instead of either "
            "ignoring it or leaning on it as the entire product. They already treat their cat's nip "
            "time as a shared ritual — they just don't have anything that looks like it belongs on "
            "the same shelf as their own gear."
        ),
        "cultural_moment": (
            "Legalization has normalized cannabis-adjacent aesthetics into mainstream home decor — "
            "wood trays, mason jars, muted earth tones are now just 'design,' not a subculture signal. "
            "At the same time, pet humanization keeps accelerating: owners want their pet's stuff to "
            "reflect their own taste, not a separate 'pet aisle' aesthetic. The tailwind is real: two "
            "trends that used to be unrelated are now speaking the same visual language."
        ),
        "assumption_stress_test": (
            "Going in, the founder believed the pun was the whole brand — a gag gift built around the "
            "name. Coming out of discovery, the pun is now the doorway, not the destination: the "
            "audience insights showed people want to actually display this, use it regularly, and take "
            "it seriously as an object — which means the design and material quality have to hold up "
            "a joke, not hide behind one."
        ),
        "changed_assumptions": [
            "The name/joke is an entry point, not the product — design quality has to carry it.",
            "The audience is not 'crazy cat lady' — it's cannabis-culture-adjacent, disposable income, design-literate.",
            "Competing on 'wellness' credibility is a trap; the real white space is premium ritual object.",
        ],
    },
    "02-strategy": {
        "positioning": (
            "The only catnip brand designed to sit on your bar cart, not hide in a kitchen drawer. "
            "We are premium-and-playful — not novelty-cheap, not clinical-wellness. Explicitly not for "
            "buyers who want the cheapest tin or the most 'serious' pet-wellness brand on the shelf."
        ),
        "one_true_thing": "We treat your cat's ritual with the same reverence as your own.",
        "audience_bet": (
            "Not 'cat owners' — specifically people who already have a ritual of their own (rolling "
            "papers, a grinder, a mason jar of something) and who view ceremony and aesthetic as part "
            "of their identity, not an indulgence. They're moving away from disposable pet-aisle junk "
            "and toward objects worth displaying."
        ),
        "category_play": (
            "Reframing the category: not competing as 'another catnip toy,' but redefining the category "
            "as 'ritual objects for pets' — a shelf that currently doesn't exist between pet care and "
            "lifestyle/home goods."
        ),
        "business_model_constraint": (
            "Premium price point ($22-28 per kit vs. $4 gas-station tins) funds real materials (linen "
            "packaging, glass jars, hand-stuffed 'joints') and keeps distribution DTC-plus-boutique "
            "rather than big-box — which also protects the premium positioning from a race-to-the-bottom "
            "price war with the cheap tins."
        ),
        "strategy_brief": (
            "For cannabis-culture-adjacent cat owners who want their cat's ritual to match their own "
            "aesthetic, who need an object worth displaying, not hiding — because existing catnip "
            "products are either juvenile novelty or clinical wellness, and neither takes the ritual "
            "seriously. Rolling Fatties is the only brand built for the shelf between your rolling tray "
            "and your cat's water bowl. We will never chase big-box distribution or drop the price to "
            "compete with gas-station tins — that's the fastest way to lose the thing that makes this work."
        ),
    },
    "03-identity": {
        "brand_name": (
            "Rolling Fatties — leans fully into the joke instead of dodging it, which is exactly what "
            "the audience insight called for: people who want a brand in on their own sense of humor, "
            "not one that either ignores the obvious pun or over-explains it."
        ),
        "name_alternatives": (
            "'Kitty High' — rejected, too on-the-nose and juvenile, reads like a gag gift rather than a "
            "ritual object. 'The Nip Club' — rejected, too vague, sounds like a subscription box, loses "
            "the cannabis-culture signal entirely. 'Pawpers' — rejected, cute wordplay but reads as pet-store "
            "aisle, undercuts the premium positioning immediately."
        ),
        "color_system": (
            "Primary: #2E7D32 (cannabis-leaf green, muted rather than neon — signals the culture without "
            "shouting it). Secondary: #C9A227 (warm brass/gold, for foil stamping and premium accents). "
            "Neutral: #F3EFE7 (unbleached linen background, matches the packaging material). Category "
            "convention is bright primary colors and cartoon faces — we deliberately break it toward "
            "something that looks more like a craft goods shelf than a pet aisle."
        ),
        "typography_direction": (
            "A vintage-leaning slab serif for the wordmark, evoking old rolling-paper branding and cigar "
            "labels, paired with a clean, restrained grotesque sans for body copy and packaging details "
            "so it reads as considered, not costume-y."
        ),
        "photography_direction": (
            "Moody, warm, low-key lighting; macro texture shots of linen, paper, and dried catnip; cats "
            "mid-bliss captured candidly, never posed or costumed. Avoid: cartoon illustration, bright "
            "clinical pet-store lighting, any imagery that plays the cat as a joke rather than the star."
        ),
        "motion_sound_direction": (
            "Slow-motion 'unrolling' reveal as the core motion signature for social and unboxing video; "
            "paper-crinkle and soft-crackle sound design; a lo-fi, unhurried soundtrack — never upbeat "
            "jingle-pop, which is the default in the pet-toy category and exactly what we're not."
        ),
        "identity_brief": (
            "Territory: a craft goods shelf that happens to be for cats, not a pet aisle that happens to "
            "reference weed culture. Mood: unhurried, a little cheeky, quietly confident. Reference points: "
            "vintage rolling-paper packaging, craft coffee bag design, apothecary jars — deliberately not "
            "other pet brands."
        ),
    },
    "04-language": {
        "voice_pillars": [
            "Reverent, not reverent-serious — we take the ritual seriously, not ourselves.",
            "Cheeky, not childish — the joke lands once, we don't lean on it in every sentence.",
            "Confident, not try-hard — we don't over-explain the pun or apologize for it.",
            "Warm, not saccharine — affectionate about cats without baby-talk.",
        ],
        "vocabulary": (
            "Use: 'sesh', 'roll', 'session', 'ritual', 'the good stuff'. Avoid: 'fur baby', 'fur mom/dad', "
            "'pawsome', 'purrfect' (any forced cat-pun wordplay beyond the brand name itself). We adopt "
            "cannabis-culture vocabulary directly rather than inventing cutesy cat-pun equivalents for it."
        ),
        "tone_spectrum": (
            "Product copy: playful and confident. Customer service: warm and direct, jokes dropped when "
            "someone has an actual problem. Social media: winking, in on the joke with the audience. "
            "Error states: dry, deadpan humor ('Well, this is a bad trip. Try again?'). Legal/compliance "
            "and shipping/safety copy: completely straight, no jokes — this is the one place seriousness "
            "matters more than voice."
        ),
        "writing_mechanics": (
            "Short sentences, lowercase brand voice in social captions, sentence case (not Title Case) in "
            "headlines. Oxford comma. Numbers under 10 spelled out in body copy. The brand name is never "
            "abbreviated or turned into a further pun ('Rollers', 'Fatty Nation', etc.) — the name itself "
            "is the one joke we make."
        ),
        "anti_patterns": [
            "Never baby-talk ('fur baby', 'pawsome').",
            "Never reference actual illegal drug use directly — the wink is at the aesthetic and ritual, not the substance.",
            "Never stack more than one pun in the same sentence.",
            "Never use cartoon mascots or costumed cats.",
        ],
        "live_examples": {
            "homepage_headline": "Roll one for the both of you.",
            "shipping_email": "Your Rolling Fatties order is on its way. Your cat has no idea what's coming. You're welcome.",
            "404_page": "Well, this is a bad trip. The page you're looking for rolled away. Head back home?",
            "social_post": "POV: you said 'just one more' and now it's been forty-five minutes and your cat has not moved. #rollingfatties",
            "product_description": "A hand-stuffed catnip roll, linen-wrapped, no cartoon cats in sight. Built for the ritual, not the gag gift shelf.",
        },
    },
    "05-expression": {
        "touchpoint_map": (
            "Discovery (social/word of mouth): job is to make people laugh once and then look twice at "
            "the packaging; failure mode is leading with the pun and nothing else. First Encounter "
            "(website): job is to confirm this is actually well-made, not a novelty item; failure mode is "
            "a joke-shop aesthetic that undercuts the premium price. Consideration (product pages/reviews): "
            "job is to answer material/safety questions in-voice; failure mode is dry, generic pet-product "
            "copy. Purchase: job is to make checkout feel like buying a craft good, not a gag gift; failure "
            "mode is discount-bin urgency messaging. Unboxing: job is the single most important brand "
            "moment — the 'reveal' has to earn the social share; failure mode is generic cardboard and a "
            "packing slip. Ongoing: job is community and restock without becoming spammy; failure mode is "
            "over-emailing like a fast-fashion brand."
        ),
        "critical_touchpoints": (
            "1) Unboxing — linen wrap, wax seal, a small card explaining the ritual, designed specifically "
            "to be filmed. 2) Social discovery — short-form video built around the slow-motion 'unroll' "
            "signature, not static product shots. 3) Packaging-as-purchase-moment — the box has to read as "
            "a craft good on a shelf, since a large share of sales will be gifted."
        ),
        "campaign_vs_brand": (
            "Seasonal drops (holiday 'stocking rolls', limited scent collaborations) are campaigns with "
            "end dates and can be louder/more novelty-forward. The core brand — name, voice, packaging "
            "system — never changes for a campaign; campaigns borrow the brand's voice, they don't bend it."
        ),
    },
    "06-system": {
        "design_system_outline": (
            "Codified: wordmark, color palette, packaging linen/wax-seal system, photography lighting "
            "rules. Flexible: seasonal scent names, limited-drop packaging accent colors, social caption "
            "specifics — as long as they stay inside the voice pillars."
        ),
        "content_system": (
            "Three content pillars: the ritual (unboxing/usage video), the cat (candid bliss moments, "
            "never staged), the craft (behind-the-scenes material/production). Weekly short-form video, "
            "biweekly email, seasonal drop campaigns quarterly."
        ),
        "usage_rules": (
            "Always OK: candid cat photography, linen/wax-seal packaging system, the five voice pillars. "
            "Needs approval: any new scent/product line extension, any co-branded partner packaging. "
            "Forbidden: cartoon mascots, direct references to illegal drug use, discount/clearance framing."
        ),
        "partner_guidelines": (
            "Co-branded work with boutique pet retailers or lifestyle brands must keep the linen/wax-seal "
            "packaging system intact — partners may add their own small stamp or insert card, but may not "
            "replace core packaging materials or introduce cartoon imagery."
        ),
        "review_process": (
            "Fast-track: social captions and email copy following the voice pillars — one founder sign-off. "
            "Escalation: any new product line, packaging change, or partner co-brand goes through a full "
            "brand review against the strategy brief before production."
        ),
        "brand_training": (
            "New hires read the strategy brief and identity brief first, then write three sample social "
            "captions and get feedback against the voice pillars before touching a live channel — "
            "internalizing the 'this, not that' pillars rather than memorizing a style guide PDF."
        ),
    },
    "07-launch": {
        "known_for": "The catnip kit people actually display, not hide in a drawer.",
        "launch_type": (
            "Soft launch to a small, engaged community first — cannabis-culture and home-aesthetic "
            "communities on social media — before any broader push, so early product feedback shapes the "
            "first restock rather than a single high-stakes launch moment."
        ),
        "launch_channels": (
            "Instagram and TikTok (aesthetic-forward, matches the unboxing/ritual content pillar) plus a "
            "small pop-up placement at boutique lifestyle retailers already selling rolling trays and "
            "mason-jar goods — deliberately not big-box pet retail, which would signal the wrong category "
            "on day one."
        ),
        "first_audience": (
            "The cannabis-culture-adjacent, home-aesthetic community identified in Discovery — chosen "
            "because their reaction sets the tone for how the broader market first sees the brand: as a "
            "craft good, not a pet-aisle novelty."
        ),
        "strategic_omissions": (
            "Holding back: broader big-box distribution, a dog-product line, and any 'wellness' health-claim "
            "messaging — all better introduced later, once the premium-ritual positioning is established "
            "and can't be read as generic pet wellness."
        ),
        "crisis_response_plan": (
            "If criticized for 'glorifying drug culture near pets': respond quickly, transparently, and "
            "without defensiveness — reiterate that the product is 100% cat-safe catnip, the wink is at "
            "aesthetic and ritual only, and let the existing warm, confident voice pillars carry the "
            "response rather than switching to corporate-legal tone."
        ),
        "post_launch_90_days": (
            "Weeks 1-4: daily unboxing content from the first community batch, direct replies to build "
            "relationship. Weeks 5-8: first restock informed by real usage feedback, first behind-the-scenes "
            "'craft' content pillar pieces. Weeks 9-12: first seasonal drop test, to see whether the "
            "campaign system holds up against the core brand without diluting it."
        ),
    },
    "08-living-brand": {
        "health_indicators": (
            "1) Do customers use 'Rolling Fatties' as the reference point when describing other catnip "
            "products ('the Rolling Fatties of X')? 2) Do loyal customers defend the premium price point "
            "unprompted in reviews/comments? 3) Does the brand attract design/content talent who cite it "
            "as a reason they want to work with it? 4) Has the core belief (treat the ritual with reverence) "
            "stayed constant across two years of seasonal drops?"
        ),
        "risk_register": (
            "Cultural drift: cannabis-adjacent aesthetics could become oversaturated/generic, diluting the "
            "signal. Growth pressure: temptation to chase big-box distribution or a dog-product line too "
            "early, diluting premium positioning. Category shifts: a larger pet-wellness brand could copy "
            "the aesthetic without the substance. Audience evolution: early adopters may want the brand to "
            "stay niche as it grows more mainstream. Crisis: any real product-safety issue would be "
            "existential given how central 'ritual object you trust' is to the positioning."
        ),
        "monitoring_plan": (
            "Monthly: review-language scan for premium-price defense and reference-point language. "
            "Quarterly: audit any co-brand/partner work against usage rules. Annually: full re-check of "
            "distribution channels against the 'no big-box' constraint from the strategy brief."
        ),
        "refresh_vs_rebrand_criteria": (
            "Refresh (evolve expression): new scent lines, seasonal packaging accents, updated photography "
            "styling — as long as the core belief and voice pillars hold. Rebrand (change the core belief): "
            "would only be warranted if the brand were forced into mass big-box distribution and could no "
            "longer credibly claim to be a premium ritual object — at that point the positioning itself, "
            "not just the expression, would need to change."
        ),
        "long_arc_statement": (
            "In 20 years, Rolling Fatties should be remembered as the brand that proved a pet product could "
            "be a genuine design object worth displaying — not for the joke in the name, but for treating "
            "an overlooked daily ritual with real craft and reverence."
        ),
    },
}

GATE_REASONING: dict[str, str] = {
    "00-spark": (
        "Names a clear tension (existing catnip products don't match the ritual/aesthetic cannabis-culture "
        "cat owners already live in) rather than a solution. The person is specific and picturable."
    ),
    "01-discovery": (
        "A genuine assumption was challenged (the pun was assumed to be the whole brand; discovery showed "
        "design quality has to carry it). Competitive landscape has real positioning analysis, not just a "
        "list of names. Audience insights describe beliefs and ritual behavior, not demographics."
    ),
    "02-strategy": (
        "Positioning and the One True Thing are specific enough that a competitor could not use the same "
        "words. The audience bet describes a worldview (ritual/ceremony as identity), not an age bracket. "
        "What the brand will never do is explicit."
    ),
    "03-identity": (
        "Every visual and sensory choice traces back to the strategy brief — the muted (not neon) green, "
        "the slab-serif wordmark, and the deliberately unhurried motion direction all serve the "
        "premium-and-playful positioning rather than personal preference."
    ),
    "04-language": (
        "Voice pillars include positive and negative definitions. Vocabulary is specific (use/avoid lists), "
        "tone shifts are defined across 5 contexts, and live examples span 5 formats — specific enough for "
        "a stranger to write a passing first draft."
    ),
    "05-expression": (
        "All 6 touchpoints are mapped with brand job, tone, and failure mode. Three critical touchpoints "
        "are designed in real detail, and campaign vs. brand thinking is clearly distinguished."
    ),
    "06-system": (
        "Design system scope, content system, usage rules, partner guidelines, review process, and brand "
        "training are all defined — complete enough for a new hire to produce on-brand work without asking "
        "for help at every step."
    ),
    "07-launch": (
        "One clear thing the brand will be known for, with the rest of the plan serving that single goal. "
        "Crisis response and a real 90-day plan are both present, and channel choice is justified by who "
        "the brand is for."
    ),
    "08-living-brand": (
        "The brand's health indicators, risks, and monitoring plan are concrete rather than vague sentiment, "
        "and the refresh-vs-rebrand criteria draw a real, usable line. The brand is more itself than when "
        "this process started."
    ),
}


def populate_example_brand() -> None:
    """Fill in all 9 phases with the Rolling Fatties example, fully completed.
    Assumes init_project() has already created the empty manifest/config."""
    manifest = load_manifest()
    now = datetime.now(UTC).isoformat()
    prior_artifacts: dict = {}

    for phase in PHASES:
        phase_id = phase["id"]
        phase_info = PHASE_REGISTRY[phase_id]
        artifacts = ARTIFACTS[phase_id]

        phase_data = {
            "phase": phase_id,
            "model": "example",
            "status": "completed",
            "started_at": now,
            "completed_at": now,
            "conversation": [
                {"role": "system", "content": phase_info["system_prompt_fn"](prior_artifacts)},
                {"role": "assistant", "content": phase_info["opening_message"]},
            ],
            "artifacts": artifacts,
            "gate_passed": True,
            "gate_reasoning": GATE_REASONING[phase_id],
        }
        save_phase(phase_id, phase_data)
        manifest["phases"][phase_id] = {
            "status": "completed",
            "started_at": now,
            "completed_at": now,
        }
        prior_artifacts[phase_id] = artifacts

    save_manifest(manifest)
