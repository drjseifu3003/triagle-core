import os
import json
import logging
import uuid
from datetime import datetime
from fastapi import FastAPI, HTTPException, Security, Depends
from fastapi.security.api_key import APIKeyHeader
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel
from groq import Groq

logging.basicConfig(level=logging.INFO, format="%(asctime)s  %(levelname)s  %(message)s")
logger = logging.getLogger(__name__)

# ── Config ─────────────────────────────────────────────────────────────────────
RAW_CATEGORIES = os.getenv(
    "EMAIL_CATEGORIES",
    "order_inquiry,quote_request,shipping_update,product_complaint,"
    "return_or_refund,billing_dispute,technical_support,sales_lead,"
    "general_inquiry,spam_or_irrelevant",
)
CATEGORIES: list[str] = [c.strip() for c in RAW_CATEGORIES.split(",")]

NEXT_ACTIONS: dict[str, str] = {
    "order_inquiry":      "Pull order from ERP and reply with status within 2 hours.",
    "quote_request":      "Route to inside sales for pricing within 1 business day.",
    "shipping_update":    "Check carrier portal and send tracking info immediately.",
    "product_complaint":  "Escalate to QA team and acknowledge receipt within 4 hours.",
    "return_or_refund":   "Initiate RMA process and send return instructions.",
    "billing_dispute":    "Flag for AR team review; do not auto-respond.",
    "technical_support":  "Create support ticket and assign to technical team.",
    "sales_lead":         "Forward to sales rep for follow-up within same business day.",
    "general_inquiry":    "Draft standard response; no escalation needed.",
    "spam_or_irrelevant": "Archive — no action required.",
}

API_KEY  = os.getenv("API_KEY", "dev-secret-key")
GROQ_KEY = os.getenv("GROQ_API_KEY", "")

# ── Auth ───────────────────────────────────────────────────────────────────────
api_key_header = APIKeyHeader(name="X-API-Key", auto_error=False)

def verify_key(key: str = Security(api_key_header)):
    if key != API_KEY:
        raise HTTPException(status_code=401, detail="Invalid or missing API key.")
    return key

# ── Schemas ────────────────────────────────────────────────────────────────────
class EmailInput(BaseModel):
    sender: str
    subject: str
    body: str

class ClassificationResult(BaseModel):
    request_id: str
    timestamp: str
    category: str
    confidence: str        # high | medium | low
    reasoning: str
    suggested_next_action: str

# ── App ────────────────────────────────────────────────────────────────────────
app = FastAPI(
    title="Triage",
    description="AI email classification for B2B customer experience teams.",
    version="1.0.0",
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_methods=["*"],
    allow_headers=["*"],
)

@app.get("/health")
def health():
    return {"status": "ok", "service": "triage", "categories": CATEGORIES}

@app.post("/classify", response_model=ClassificationResult, dependencies=[Depends(verify_key)])
def classify(email: EmailInput):
    request_id = str(uuid.uuid4())[:8]
    logger.info(f"[{request_id}] from={email.sender!r} subject={email.subject!r}")

    prompt = f"""You are an email classifier for a manufacturing and industrial distribution company's Customer Experience team.

Classify the following inbound email into exactly ONE of these categories:
{json.dumps(CATEGORIES, indent=2)}

Rules:
- Choose the single best-fit category.
- Confidence: "high" (very clear), "medium" (reasonably clear), "low" (ambiguous).
- Reasoning: one concise sentence.

Email:
Sender: {email.sender}
Subject: {email.subject}
Body:
{email.body}

Respond ONLY with valid JSON — no preamble, no markdown:
{{
  "category": "<category>",
  "confidence": "<high|medium|low>",
  "reasoning": "<one sentence>"
}}"""

    try:
        client = Groq(api_key=GROQ_KEY)
        message = client.chat.completions.create(
            model="llama-3.3-70b-versatile",
            max_tokens=300,
            messages=[{"role": "user", "content": prompt}],
        )
        result = json.loads(message.choices[0].message.content.strip())
    except json.JSONDecodeError as e:
        logger.error(f"[{request_id}] JSON parse error: {e}")
        result = {"category": "general_inquiry", "confidence": "low", "reasoning": "Classification failed; defaulting to general inquiry."}
    except Exception as e:
        logger.error(f"[{request_id}] API error: {e}")
        raise HTTPException(status_code=502, detail="Triage service temporarily unavailable.")

    category = result.get("category", "general_inquiry")
    if category not in CATEGORIES:
        logger.warning(f"[{request_id}] Unknown category '{category}' — falling back.")
        category = "general_inquiry"

    out = ClassificationResult(
        request_id=request_id,
        timestamp=datetime.utcnow().isoformat() + "Z",
        category=category,
        confidence=result.get("confidence", "low"),
        reasoning=result.get("reasoning", ""),
        suggested_next_action=NEXT_ACTIONS.get(category, "Review manually."),
    )
    logger.info(f"[{request_id}] → {category} ({out.confidence})")
    return out