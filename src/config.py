"""One place for model ids, paths and the numbers the workflow's code enforces."""

import os
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent

# --- Amazon Bedrock -----------------------------------------------------------
# Credentials come from the named profile in AWS_PROFILE; nothing is committed.
AWS_PROFILE = os.getenv("AWS_PROFILE")
AWS_REGION = os.getenv("AWS_DEFAULT_REGION", "us-east-1")
CHAT_MODEL_ID = os.getenv("CHAT_MODEL_ID", "amazon.nova-lite-v1:0")
EMBED_MODEL_ID = os.getenv("EMBED_MODEL_ID", "amazon.titan-embed-text-v2:0")
CHAT_TEMPERATURE = 0.0
CHAT_MAX_TOKENS = 1000
# Adaptive client-side retries: on-demand Bedrock quotas throttle bursts of calls.
BOTO_RETRIES = {"max_attempts": 10, "mode": "adaptive"}
INGEST_BATCH = 8

# On-demand prices in us-east-1, USD per 1,000 tokens (AWS Bedrock pricing page).
PRICE_PER_1K = {
    "amazon.nova-lite-v1:0": {"input": 0.00006, "output": 0.00024},
    "amazon.titan-embed-text-v2:0": {"input": 0.00002, "output": 0.0},
}

# --- Data, vector store, logs ---------------------------------------------------
DOCS_DIR = ROOT / "data" / "docs"
DB_PATH = Path(os.getenv("COHORT_DB_PATH", ROOT / "data" / "cohort.db"))
CHROMA_DIR = Path(os.getenv("CHROMA_DIR", ROOT / "chroma_db"))
COLLECTION_NAME = "cohort_ops_docs"
NOTES_COLLECTION_NAME = "course_notes"
NOTES_VECTORS = ROOT / "data" / "notes_vectors.npz"  # saved embeddings, so a fresh clone need not make 2,000 calls
LOG_DIR = Path(os.getenv("LOG_DIR", ROOT / "logs"))
WORKFLOW_LOG = LOG_DIR / "workflow.jsonl"
SIMULATED_ACTIONS_LOG = LOG_DIR / "simulated_actions.jsonl"
ESCALATION_QUEUE = LOG_DIR / "escalations.jsonl"
CHECKPOINT_DB = LOG_DIR / "checkpoints.sqlite"

# --- Chunking & retrieval (R-01, R-02) -------------------------------------------
CHUNK_SIZE = 900
CHUNK_OVERLAP = 120
RETRIEVER_K = 4  # four chunks fit a policy's clauses plus a neighbour, at low token cost
RETRIEVER_FETCH_K = 12  # MMR re-ranks 12 candidates so the 4 kept are not near-duplicates
RETRIEVER_LAMBDA = 0.6  # leans to relevance, with some diversity
# The daily notes are a separate collection: at ~25 times the size, they would crowd our own documents
# out of a shared top 4. A section of a lesson is usually under 1,500 characters, so it stays whole.
NOTES_CHUNK_SIZE = 1500
NOTES_CHUNK_OVERLAP = 150
NOTES_K = 3  # added to RETRIEVER_K for lesson questions
# HOME_SEARCH_NOTES=0 reproduces the desk before the notes were added (see src/eval_notes.py).
HOME_SEARCH_NOTES = os.getenv("HOME_SEARCH_NOTES", "1") != "0"
# Filter ops-route retrieval to doc_type="policy" (measured as a side experiment; see README).
OPS_POLICY_FILTER = os.getenv("OPS_POLICY_FILTER", "1") != "0"
# R-16 change: list the retrieved doc ids in the grounded-answer prompt as the only ids it may
# cite. On by default (the "after"); CITE_ALLOWLIST=0 reproduces the "before".
CITE_ALLOWLIST = os.getenv("CITE_ALLOWLIST", "1") != "0"

# --- Workflow limits the code enforces -------------------------------------------
MAX_RETRIES = 2  # a rejected draft is retried at most twice, then sent to a trainer
ROUTES = ("curriculum_qa", "ops_request", "trainer_escalation", "out_of_scope")
REQUEST_TYPES = ("extension", "qc_retake", "excused_absence")
ACTION_TYPES = {
    "extension": "grant_extension",
    "qc_retake": "schedule_qc_retake",
    "excused_absence": "record_excused_absence",
}
GOVERNING_POLICY = {"extension": "POL-EXT", "qc_retake": "POL-QC", "excused_absence": "POL-ATT"}

# Policy numbers, mirrored from data/docs/policy-*.md so code can check drafts.
EXT_MAX_HOURS = 48
EXT_DEFAULT_HOURS = 24
EXT_MIN_ATTENDANCE = 80.0
EXT_LATEST_DUE = "2026-12-23T23:59"
QC_MAX_RETAKES = 2
QC_MIN_ATTENDANCE = 75.0
ABSENCE_MAX_EXCUSED = 3

I_DO_NOT_KNOW = "I do not know."
