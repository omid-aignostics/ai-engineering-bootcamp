"""The fixed questions about each trial, the answer options, and the quote check.

Shared by the labelling page (label_page.py), the golden set (data/golden/) and, later,
Claude's reading step (reader.py), so humans and Claude answer exactly the same questions
in exactly the same format. That is what makes the eval a fair comparison.

Every answer is about patients WITH the condition in the question:
    required     only patients with this can join
    ruled_out    patients with this cannot join
    allowed      patients with or without this can join
    depends      only under conditions (say which in a note)
    doesnt_say   the trial text does not cover it
"""

import re

ANSWERS = {
    "required": "Required: only patients with this",
    "ruled_out": "Ruled out: patients with this cannot join",
    "allowed": "Allowed: with or without this is fine",
    "depends": "Depends: only under conditions (add a note)",
    "doesnt_say": "Doesn't say",
}

# (id, question, guidance for labelling)
QUESTIONS = [
    ("q0", "Is the trial for people with breast cancer?",
     "Required = breast cancer only. Allowed = several cancer types, breast cancer among them. "
     "Ruled out = not for breast cancer (the app drops these trials). Never shown to users."),
    ("q1a", "Hormone receptor-positive cancer (HR+, ER+ or PR+)?",
     "ER-low (1-10%) counts as HR+ only if the text treats it so; otherwise pick 'depends' and note it."),
    ("q1b", "HER2-positive cancer?",
     "HER2-low is NOT HER2-positive. A trial for HER2-low or HER2-negative cancer rules out HER2-positive."),
    ("q1c", "Triple-negative cancer (TNBC)?",
     "HR-negative and HER2-negative. A trial only for HR+ or only for HER2+ rules TNBC out."),
    ("q2", "Has the cancer spread to other parts of the body (metastatic, stage IV)?",
     "'Locally advanced' alone is not spread. A trial only for early cancer rules spread out."),
    ("q3", "Has the cancer spread to the brain?",
     "'Treated, stable brain metastases allowed' = depends. 'No brain metastases' = ruled out."),
    ("q4", "Has the patient had chemotherapy before?",
     "About any earlier chemotherapy, for this cancer. 'No more than 1 prior line' = depends."),
    ("q5", "Has the patient had hormone (endocrine) therapy before?",
     "Tamoxifen, aromatase inhibitors, fulvestrant and similar."),
    ("q6", "Has the patient had HER2-targeted treatment before?",
     "Trastuzumab, pertuzumab, T-DM1, T-DXd and similar."),
    ("q7", "Can the patient manage daily activities alone (ECOG 0-1)?",
     "A trial requiring ECOG 0-1 = required. ECOG 0-2 = allowed. No ECOG rule = doesn't say."),
    ("q8", "Newly diagnosed and not treated yet?",
     "Required = only untreated patients. Ruled out = earlier treatment is required."),
]
QUESTION_IDS = [q[0] for q in QUESTIONS]

# Trials labelled on every question (the other 20 get question 0 only). Chosen 2026-12-03 for
# variety and moderate length: the three breast cancer filter cases, HR+, HER2+, TNBC,
# HER2-low, men only, and observational studies. The prostate trial NCT06952803 needs q0 only.
FULL_SET = [
    "NCT04585750",  # many cancer types, breast among them (q0 must be 'allowed')
    "NCT07806266",  # condition typo "Beast Cancer"
    "NCT07311083",  # condition only "Microbiome", triple-negative lifestyle study
    "NCT05696626",  # HR+, metastatic, treatment
    "NCT05704829",  # HER2-positive, before surgery, treatment
    "NCT07173751",  # triple-negative, metastatic, treatment
    "NCT06324357",  # HER2 mutations, dose finding
    "NCT05573893",  # HER2-low, observational
    "NCT07563595",  # ER+, ESR1 mutation, observational
    "NCT07960693",  # men only, observational
]


def trial_text(study: dict) -> str:
    """Everything a quote may come from: titles, conditions, keywords, summary and entry rules."""
    ident = study.get("identificationModule", {})
    cond = study.get("conditionsModule", {})
    parts = [ident.get("briefTitle", ""), ident.get("officialTitle", ""),
             "; ".join(cond.get("conditions", [])), "; ".join(cond.get("keywords", [])),
             study.get("descriptionModule", {}).get("briefSummary", ""),
             study.get("eligibilityModule", {}).get("eligibilityCriteria", "")]
    return "\n\n".join(p for p in parts if p)


def _normal(text: str) -> str:
    """Ignore what copying changes: markdown escapes (\\[ \\> ...), bullets, spaces and line breaks."""
    text = re.sub(r"\\(.)", r"\1", text)
    text = text.replace(" ", " ")
    return re.sub(r"\s+", " ", text).strip().lower()


def quote_found(quote: str, text: str) -> bool:
    """True if the quote appears in the text, word for word (apart from the differences above)."""
    q = _normal(quote).strip(" *-•")
    return len(q) >= 3 and q in _normal(text)
