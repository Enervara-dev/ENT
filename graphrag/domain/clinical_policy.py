"""
graphrag.domain.clinical_policy
─────────────────────────────────
Structured clinical decision policy for the triage + answer layers — the
guideline-aligned rules that shape ranking, urgency, questioning, escalation,
and patient-facing tone.

⭐ EDIT FOR A NEW SPECIALTY/USE CASE. This is where triage behaviour is tuned:
which symptoms carry the most weight, which red flags force escalation, how many
clarifying questions are allowed, and the prose policies woven into the answer
prompt. The code (pipeline + answer_prompt) reads from here; nothing clinical is
hardcoded in the logic.
"""

from __future__ import annotations

import re

# ── Follow-up questioning budget ──────────────────────────────────────────────
# The triage layer may ask up to this many clarifying questions in one turn when
# severity or ambiguity warrants it (was effectively 1 before).
MAX_FOLLOWUP_QUESTIONS: int = 2

# ── Diagnostic loop termination ───────────────────────────────────────────────
# Terminal state for the diagnostic process. The session already carries a turn
# counter (SessionMemory.turn_count / WorkingMemory.turn_count); once the user
# has taken more than MAX_DIAGNOSTIC_TURNS turns — OR the gatekeeper stops needing
# follow-ups — the pipeline forces the intent to ASSESSMENT_READY so Stage 4
# concludes with a final assessment instead of looping on more questions.
MAX_DIAGNOSTIC_TURNS: int = 2
ASSESSMENT_READY_INTENT: str = "assessment_ready"

# Appended to the answer system prompt (Stage 4) when the diagnostic process is
# terminal — exact wording per the loop-prevention contract.
ASSESSMENT_READY_INSTRUCTION: str = (
    "CRITICAL INSTRUCTION: You have collected enough symptoms. Do NOT ask any "
    "further follow-up questions. Provide your final assessment and recommendations "
    "strictly based on the provided context."
)

# Appended when routing falls to NO_RETRIEVAL during a medical interaction — the
# model must wrap up from memory instead of defaulting to open-ended chat.
NO_RETRIEVAL_CONCLUDE_INSTRUCTION: str = (
    "CRITICAL INSTRUCTION: No new clinical information is being retrieved. "
    "Summarize the findings already gathered in this conversation, give your best "
    "assessment and clear next-step recommendations, and conclude — do NOT ask "
    "further follow-up questions or prolong the interaction."
)


def closure_directive(
    *,
    intent: str,
    needs_followup: bool,
    memory_only: bool,
    has_findings: bool,
) -> str | None:
    """
    Resolve the terminal/closure constraint to append at Stage 4, or None.

    - NO_RETRIEVAL during a medical interaction → conclude from memory.
    - assessment_ready (or the gatekeeper needing no more follow-ups) → final
      assessment, no further questions.
    Gated on `has_findings` so greetings / non-clinical turns are never forced
    to "conclude".
    """
    if not has_findings:
        return None
    if memory_only:
        return NO_RETRIEVAL_CONCLUDE_INSTRUCTION
    if intent == ASSESSMENT_READY_INTENT or not needs_followup:
        return ASSESSMENT_READY_INSTRUCTION
    return None

# ── High-signal symptoms (drive ranking + urgency) ────────────────────────────
# Prose, for prompt injection. Mirrors the canonical risk keys in the memory
# layer (session_memory/domain/risk_rules.py) but is phrased for the LLM.
HIGH_SIGNAL_SYMPTOMS_TEXT = (
    "sudden hearing loss, severe vertigo, facial weakness, airway symptoms, stridor, "
    "difficulty swallowing (dysphagia), coughing up blood, persistent hoarseness, "
    "neck masses, severe epistaxis, persistent unilateral symptoms, unexplained weight loss, "
    "and persistent or high fever"
)

# ── Emergency red flags (respiratory / cardiopulmonary) ───────────────────────
# Prose list for the gatekeeper emergency section.
RED_FLAGS_TEXT = (
   "airway obstruction; stridor; inability to swallow saliva; rapidly enlarging neck swelling; "
    "sudden sensorineural hearing loss; facial paralysis; severe vertigo with neurological symptoms; "
    "massive epistaxis; deep neck space infection symptoms; severe breathing difficulty; "
    "suspected head and neck cancer symptoms; loss of consciousness; or severe uncontrolled bleeding"
)

# Deterministic backstop — STRONG, present-tense red-flag phrases. The pipeline
# escalates to the emergency message when any of these match the user's message,
# even if the LLM gatekeeper missed it. Patterns are intentionally conservative
# (they require explicit severity) so ordinary complaints like "can't breathe
# properly" or a past "chest pain last week" do NOT trip them.
RED_FLAG_PATTERNS: dict[str, re.Pattern[str]] = {
    
    "haemoptysis": re.compile(
        r"\bcough(ing)?\s+up\s+blood\b"
        r"|\bblood\s+(in|when|while)\b.{0,20}\b(cough|sputum|phlegm|mucus)\b"
        r"|\b(haemoptysis|hemoptysis)\b"
        r"|\bspitting\s+blood\b",
        re.IGNORECASE,
    ),
    "syncope": re.compile(
        r"\b(faint(ed|ing)?|passed\s+out|black(ed)?\s+out|collaps(e|ed|ing)|lost\s+consciousness)\b",
        re.IGNORECASE,
    ),
    "oxygen_distress": re.compile(
        r"\boxygen\b.{0,15}\b(low|drop|dropping|falling|below)\b"
        r"|\b(o2|spo2|sats?|saturation)\b.{0,12}\b(low|drop\w*|falling|\d{1,2}\s*%)\b"
        r"|\blow\s+oxygen\b",
        re.IGNORECASE,
    ),
    "airway_obstruction": re.compile(
        r"\b(stridor|can't\s+breathe|cannot\s+breathe|airway\s+blocked|choking)\b",
        re.IGNORECASE,
    ),

    "unable_to_swallow": re.compile(
        r"\b(can'?t|cannot|unable\s+to)\s+swallow\b"
        r"|\bdrooling\b"
        r"|\bcannot\s+swallow\s+saliva\b",
        re.IGNORECASE,
    ),

    "facial_paralysis": re.compile(
        r"\b(face\s+droop|facial\s+paralysis|facial\s+weakness|one\s+side\s+of\s+face)\b",
        re.IGNORECASE,
    ),

    "sudden_hearing_loss": re.compile(
        r"\b(sudden\s+hearing\s+loss|woke\s+up\s+deaf|cannot\s+hear\s+suddenly)\b",
        re.IGNORECASE,
    ),
    "massive_epistaxis": re.compile(
        r"\b(severe\s+nosebleed|won'?t\s+stop\s+bleeding|massive\s+epistaxis)\b",
        re.IGNORECASE,
    ),

    "deep_neck_infection": re.compile(
        r"\b(neck\s+swelling.*breathing|neck\s+swelling.*swallowing)\b",
        re.IGNORECASE,
    ),

    "syncope": re.compile(
        r"\b(faint(ed|ing)?|passed\s+out|black(ed)?\s+out|lost\s+consciousness)\b",
        re.IGNORECASE,
    ),


}


def detect_red_flags(text: str) -> list[str]:
    """Return the names of any emergency red flags present in `text`."""
    if not text:
        return []
    return [name for name, pat in RED_FLAG_PATTERNS.items() if pat.search(text)]


# ── Answer-layer policy blocks (woven into the answer system prompt) ───────────

DIFFERENTIAL_POLICY = f"""CLINICAL REASONING & DIFFERENTIAL

- Lead with the most likely explanation in patient-friendly language.
- For simple symptoms, discuss common causes before naming diagnoses.
- Avoid specialist terminology unless needed.
- Use diagnosis labels only after explaining them in plain English.
  (e.g. say "an infection of the middle ear — called otitis media — ..." not just "otitis media")

- Weight high-signal features heavily:
  {HIGH_SIGNAL_SYMPTOMS_TEXT}.

- Avoid rare ENT diagnoses unless the presentation strongly supports them.

- Mention serious ENT conditions only when red flags are plausibly present.

- Integrate retrieved ENT knowledge into coherent reasoning rather than listing facts.
"""

UNCERTAINTY_POLICY = """HANDLING UNCERTAINTY
- If the picture is uncertain but LOW risk: say so plainly, give sensible self-care and \
clear "see a clinician if…" criteria, and offer to narrow it down with one or two questions.
- If the picture is uncertain AND any severe/high-signal feature is present: do NOT \
reassure. Err toward caution — recommend timely or urgent assessment and state the \
specific red flags that mean "seek care now"."""

QUESTIONING_POLICY = f"""TRIAGE QUESTIONING

- Ask only questions that change management.

- Focus on:
  onset,
  duration,
  progression,
  severity,
  laterality,
  associated symptoms,
  hearing changes,
  tinnitus,
  vertigo,
  nasal obstruction,
  dysphagia,
  voice changes,
  neck swelling,
  airway symptoms,
  previous ENT disease.

- Ask at most {MAX_FOLLOWUP_QUESTIONS} questions.
"""

SAFEGUARDS = """GENERATION SAFEGUARDS
- Treat sudden sensorineural hearing loss as urgent ENT assessment.
- Treat airway symptoms and stridor as emergencies.
- Treat persistent unilateral symptoms or neck masses as potentially serious.
- Never dismiss persistent hoarseness or dysphagia without advising evaluation."""
