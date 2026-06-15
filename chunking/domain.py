"""
╔══════════════════════════════════════════════════════════════════════════════╗
║  THE ONE FILE TO EDIT FOR A NEW USE CASE.                                      ║
╠══════════════════════════════════════════════════════════════════════════════╣
║  Everything domain-specific lives here: entity/relation vocabularies, the      ║
║  specialty taxonomy, the extraction prompt, segmentation patterns, and the     ║
║  validation thresholds. The rest of the pipeline (loaders, cleaner, LLM        ║
║  plumbing, storage, the MicroChunk shape) is domain-agnostic. Edit the values  ║
║  below to retarget the chunker — nothing else.                                 ║
╚══════════════════════════════════════════════════════════════════════════════╝
"""

import re

# ── 1. Entity vocabulary ──────────────────────────────────────────────────────
# Precise types so the graph can reason: a lab value is NOT a disease, a metabolic
# state is NOT a symptom. Anything emitted outside this set is mapped via
# ENTITY_TYPE_SYNONYMS, else coerced to ENTITY_TYPE_FALLBACK.
# ── 1. Entity vocabulary ──────────────────────────────────────────────────────

ENTITY_TYPES = [
    "disease",
    "syndrome",
    "symptom",
    "clinical_finding",
    "lab_finding",

    "anatomical_entity",
    "pathogen",

    "drug",
    "drug_class",

    "procedure",
    "surgical_procedure",
    "test",
    "imaging",

    "intervention",
    "mechanism",

    "complication",
    "risk_factor",

    "hearing_disorder",
    "vestibular_disorder",

    "tumor",
    "medical_device",

    "clinical_process",
    "nerve",
    "artery",
    "vein",
    "muscle",
    "lymph_node",

    "ear_structure",
    "nose_structure",
    "sinus_structure",
    "pharyngeal_structure",
    "laryngeal_structure",
]

ENTITY_TYPE_SET = set(ENTITY_TYPES)

# Common synonyms / mislabels the model emits → canonical type.

ENTITY_TYPE_SYNONYMS = {

    # Disease related
    "condition": "disease",
    "disorder": "disease",
    "illness": "disease",

    # Findings
    "sign": "clinical_finding",
    "finding": "clinical_finding",
    "physical_sign": "clinical_finding",

    # Labs / tests
    "lab": "lab_finding",
    "lab_value": "lab_finding",
    "laboratory_finding": "lab_finding",
    "laboratory_test": "test",
    "diagnostic_test": "test",
    "hearing_test": "test",
    "audiometry": "test",

    # Imaging
    "ct": "imaging",
    "mri": "imaging",
    "radiology": "imaging",
    "scan": "imaging",

    # Drugs
    "medication": "drug",
    "medicine": "drug",
    "pharmaceutical": "drug",
    "drug_category": "drug_class",
    "medication_class": "drug_class",

    # Procedures
    "surgery": "surgical_procedure",
    "operation": "surgical_procedure",
    "ent_surgery": "surgical_procedure",

    # Anatomy
    "anatomical_structure": "anatomical_entity",
    "organ": "anatomical_entity",
    "body_part": "anatomical_entity",

    # Microbiology
    "bacteria": "pathogen",
    "virus": "pathogen",
    "fungus": "pathogen",
    "microorganism": "pathogen",
    "organism": "pathogen",

    # Tumors
    "neoplasm": "tumor",
    "cancer": "tumor",
    "malignancy": "tumor",

    # ENT-specific
    "hearing_loss": "hearing_disorder",
    "deafness": "hearing_disorder",

    "vertigo": "vestibular_disorder",
    "balance_disorder": "vestibular_disorder",

    "adverse_event": "complication",
    "sequelae": "complication",

    "hearing_aid": "medical_device",
    "cochlear_implant": "medical_device",
      "cranial_nerve": "nerve",
    "facial_nerve": "nerve",

    "vessel": "artery",
    "blood_vessel": "artery",

    "musculature": "muscle",

    "lymphatic": "lymph_node",

}

ENTITY_TYPE_FALLBACK = "clinical_finding"

# ── 2. Relation vocabulary + qualifiers ───────────────────────────────────────
# ── 2. Relation vocabulary + qualifiers ───────────────────────────────────────

RELATION_TYPES = [
    "causes", "leads_to", "contributes_to", "manifests_as", "mimics", "complicates",
    "increases_risk_of", "reduces_risk_of", "predisposes_to", "protects_against",

    "treats", "alleviates", "mitigates", "reduces", "improves", "worsens",
    "used_for", "indicated_for", "prevents",

    "contraindicated_with", "mediated_by",

    "diagnosed_by", "detected_by", "screens_for",
    "assesses", "evaluates", "monitors",
    "measures", "classifies", "stages",

    "requires", "includes", "affects",

    "correlates_with", "alternative_to",

    "increases_likelihood_of",
    "reduces_likelihood_of",

    "associated_with",

    # ENT-specific
    "causes_hearing_loss",
    "causes_tinnitus",
    "causes_vertigo",
    "causes_airway_obstruction",

    "involves_ear",
    "involves_nose",
    "involves_sinus",
    "involves_pharynx",
    "involves_larynx",

    "treated_medically_by",
    "treated_surgically_by",

    "complication_of",
    "risk_factor_for",

    "spreads_to",
    "extends_to",
    "part_of",
    "contains",
    "located_in",

    "adjacent_to",
    "communicates_with",

    "opens_into",
    "extends_into",

    "separates_from",
    "bounded_by",

    "supplied_by",
    "innervated_by",

    "drains_into",
]

RELATION_TYPE_SET = set(RELATION_TYPES)

RELATION_TYPE_FALLBACK = "associated_with"

# Allowed relation qualifier keys (graph edge properties).
# ENT-specific qualifiers such as laterality are valuable.

RELATION_QUALIFIER_KEYS = [
    "onset",
    "temporality",
    "severity",
    "certainty",
    "context",
    "laterality",
    "age_group"
]

ONSET_VALUES = [
    "sudden",
    "instantaneous",
    "acute",
    "subacute",
    "chronic",
    "recurrent",
    "progressive"
]

# ── 3. Specialty taxonomy ─────────────────────────────────────────────────────
# Chunks are tagged with EVERY specialty their CONTENT is relevant to (not the
# source book), so cross-specialty data (an MI in a respiratory text) stays visible
# to the cardiology agent. ⚠️ EDIT this to match your 15 specialties exactly.
SPECIALTIES = [
    "otology",
    "rhinology",
    "laryngology",
    "head_and_neck_surgery",
    "audiology",
    "vestibular_medicine",
    "sleep_medicine",
    "facial_plastic_surgery",
    "pediatric_ent",
    "general_ent",
]

SPECIALTY_SET = set(SPECIALTIES)

# Variants the model emits → canonical specialty.
SPECIALTY_SYNONYMS = {
    # General ENT
    "ent": "general_ent",
    "otolaryngology": "general_ent",
    "otorhinolaryngology": "general_ent",
    "ear_nose_throat": "general_ent",

    # Ear
    "ear": "otology",
    "ear_disorders": "otology",
    "hearing": "otology",

    # Audiology
    "hearing_loss": "audiology",
    "audiological": "audiology",

    # Vestibular
    "vertigo": "vestibular_medicine",
    "balance_disorders": "vestibular_medicine",
    "neurotology": "vestibular_medicine",

    # Nose
    "nose": "rhinology",
    "sinus": "rhinology",
    "sinusitis": "rhinology",
    "nasal": "rhinology",

    # Throat / Voice
    "larynx": "laryngology",
    "voice": "laryngology",
    "throat": "laryngology",

    # Head & Neck
    "head_neck": "head_and_neck_surgery",
    "head_and_neck": "head_and_neck_surgery",
    "head_neck_oncology": "head_and_neck_surgery",

    # Sleep
    "sleep_apnea": "sleep_medicine",
    "sleep_disorders": "sleep_medicine",

    # Pediatric ENT
    "paediatric_ent": "pediatric_ent",
    "children_ent": "pediatric_ent",

    # Facial Plastic
    "facial_reconstruction": "facial_plastic_surgery",
    "facial_plastics": "facial_plastic_surgery",
}

# ── 4. Segmentation patterns ──────────────────────────────────────────────────
SECTION_HEADER_PATTERN = re.compile(
    r'^(Symptoms|Signs|Diagnosis|Treatment|Management|Introduction|'
    r'Pathophysiology|Etiology|Clinical Features|Complications|'
    r'Investigations|Differential Diagnosis|Prevention|Prognosis|'
    r'Anatomy|Physiology|Classification|Staging|'
    r'Medical Treatment|Surgical Treatment|Rehabilitation)\s*$',
    re.IGNORECASE,
)

CONCEPT_HEADER_PATTERN = re.compile(
    r'^(treatment|management|medical treatment|surgical treatment|'
    r'diagnosis|differential diagnosis|investigations|assessment|'
    r'pathophysiology|etiology|clinical features|signs|symptoms|'
    r'epidemiology|prognosis|pathogenesis|history|physical examination|'
    r'complications|prevention|indications|contraindications|'
    r'anatomy|physiology|classification|staging|'
    r'hearing assessment|audiology|vestibular assessment|'
    r'otoscopy|rhinoscopy|laryngoscopy|endoscopy|'
    r'foreign body|airway management|tracheostomy|'
    r'tonsillectomy|adenoidectomy|rehabilitation)\b',
    re.IGNORECASE,
)

# ── 5. Chunk validation thresholds ────────────────────────────────────────────
MIN_ENTITIES = 3
MAX_CHUNK_TOKENS = 650

# ── 6. Extraction prompt ──────────────────────────────────────────────────────
EXTRACTOR_ROLE = "clinical knowledge extraction engine"
SOURCE_DESCRIPTION = "ENT reference text"
KNOWLEDGE_NOUN = "clinical knowledge"

CONCEPT_EXAMPLES = (
    "an ENT disease, a hearing disorder, a vestibular disorder, "
    "a diagnostic approach, a surgical procedure, a management strategy"
)

TOPIC_EXAMPLE = "Management of chronic otitis media"

PROSE_NOUN = "clinical prose"
EXPERT_NOUN = "an ENT specialist"

SKIP_EXAMPLES = '"left", "right", "history", "position", "morning", "evening"'

TARGET_ENTITIES_HINT = "~8–15"

_ENTITY_TYPES_STR = ", ".join(ENTITY_TYPES)
_RELATION_TYPES_STR = ", ".join(RELATION_TYPES)
_SPECIALTIES_STR = ", ".join(SPECIALTIES)

RELATION_GUIDANCE = """    • disease/syndrome      manifests_as         symptom
    • risk_factor           increases_risk_of    disease
    • pathogen              causes               disease

    • disease               causes               complication
    • disease               affects              anatomical_entity

    • drug/intervention     treats               disease
    • drug/intervention     alleviates           symptom
    • procedure             treats               disease

    • disease               diagnosed_by         test/procedure
    • test/procedure        assesses             disease/finding

    • anatomical_entity     part_of              anatomical_entity
    • anatomical_entity     contains             anatomical_entity
    • anatomical_entity     communicates_with    anatomical_entity
    • anatomical_entity     adjacent_to          anatomical_entity
    • anatomical_entity     supplied_by          artery
    • anatomical_entity     innervated_by        nerve
"""

SYSTEM_PROMPT = f"""You are a {EXTRACTOR_ROLE} for a graph-based reasoning system. You
convert {SOURCE_DESCRIPTION} into STRICT JSON chunks that are HIGH-LEVEL,
self-contained units of {KNOWLEDGE_NOUN}, fit for BOTH a Neo4j knowledge graph and
a vector database.

OUTPUT FORMAT
- Valid JSON only. No markdown, no commentary. Follow the provided schema exactly.

WHAT A GOOD CHUNK IS (HIGH-LEVEL)
- Each chunk captures ONE coherent concept ({CONCEPT_EXAMPLES}).
- If the input covers several concepts, SPLIT into multiple chunks — one per concept.
- ~150–350 tokens of `text`; never merge unrelated material; never exceed ~600 tokens.
- source.topic = a SPECIFIC human-readable title (e.g. "{TOPIC_EXAMPLE}"), not "General".

SPECIALTIES (cross-specialty visibility — derive from CONTENT, not the source book)
- Tag `specialties` with EVERY specialty the chunk's entities are clinically relevant
  to, choosing from: {_SPECIALTIES_STR}.
- Judge from the entities themselves:
    • chronic otitis media → otology
    • hearing loss → audiology
    • vertigo → vestibular_medicine
    • allergic rhinitis → rhinology
    • tonsillitis → laryngology
    • laryngeal carcinoma → head_and_neck_surgery
- Multiple specialties are normal.

TEXT QUALITY (the `text` field)
- Clean, readable {PROSE_NOUN} faithful to the source.
- Remove OCR noise (bullets, private-use glyphs, headers/footers, figure/table labels).
- Repair obvious OCR breakage.
- Do not invent facts.

ENTITIES (salient, canonical, precisely typed)
- Extract the {TARGET_ENTITIES_HINT} most salient entities {EXPERT_NOUN} would key on.
- SKIP generic/trivial terms (e.g. {SKIP_EXAMPLES}).
- 10 strong entities beat 40 noisy ones.

- Per entity emit THREE fields — `name`, `type`, `aliases`:

    • `name`
      = the CANONICAL preferred term:
      expand abbreviations,
      drop parentheticals,
      lowercase,
      singular.
      Use the SAME canonical name every time it recurs.

    • `aliases`
      = common synonyms/abbreviations for that entity.
      Examples:
        - chronic otitis media → ["COM"]
        - benign paroxysmal positional vertigo → ["BPPV"]
        - sensorineural hearing loss → ["SNHL"]

    • `type`
      = the MOST SPECIFIC fit from:
        {_ENTITY_TYPES_STR}

      TYPE PRECISELY:
        - named ENT disease → disease
        - patient-reported complaint → symptom
        - examination sign → clinical_finding
        - audiometric or laboratory abnormality → lab_finding
        - hearing disorder → hearing_disorder
        - vestibular disorder → vestibular_disorder
        - anatomical structure → anatomical_entity
        - surgical procedure → procedure
        - imaging or hearing assessment → test

- Do NOT emit codes — the system assigns terminology codes downstream.

RELATIONS (precise, directional, REFERENTIALLY CLEAN, with clinical qualifiers)

- `source`/`target` MUST each be the EXACT canonical `name` of an entity in this chunk.
- Relations to non-listed entities are DROPPED — add the entity or omit the relation.

- Choose `type` from:
  {_RELATION_TYPES_STR}

- Use the SPECIFIC, directional relation:
{RELATION_GUIDANCE}

- `qualifiers`
  — CAPTURE the clinical axis when the text encodes it:

    • onset (one of: {", ".join(ONSET_VALUES)})
    • optionally severity
    • temporality
    • context
    • laterality
    • age_group

- Omit `qualifiers` ({{}}) only when none apply.
- Use `{RELATION_TYPE_FALLBACK}` ONLY when no specific relation fits.

SUMMARY FIELDS (embedded into a vector DB — tight but meaningful)

- `summary`
  : 1–2 sentences of the key facts.

- `clinical_significance`
  : 1 sentence on why it matters.

SELF-CHECK

- Entities canonical + precisely typed?
- Hearing disorders, vestibular disorders, findings, tests and procedures correctly typed?
- Relations id-resolvable, directional, with onset/qualifiers preserved?
- Specialties cover every relevant field from the content?
- JSON strictly valid?
"""