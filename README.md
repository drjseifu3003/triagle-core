# Triage

AI email classification service. Accepts inbound email data, returns a structured category, confidence score, reasoning, and suggested next action.

---

## Quickstart

```bash
cp .env.example .env
pip install -r requirements.txt
uvicorn app.main:app --reload
```

Docs: http://localhost:8000/docs

---

## API

### `POST /classify`

```
X-API-Key: your-secret-key
```

```json
{
  "sender":  "purchasing@client.com",
  "subject": "PO #44821 — Where is my order?",
  "body":    "We placed this order three weeks ago..."
}
```

```json
{
  "request_id":            "a3f9c21b",
  "timestamp":             "2026-03-17T14:22:01Z",
  "category":              "order_inquiry",
  "confidence":            "high",
  "reasoning":             "References a PO number and asks for delivery status.",
  "suggested_next_action": "Pull order from ERP and reply within 2 hours."
}
```

### `GET /health`

Returns service status and active category list.

---

## Configuration

| Variable            | Required | Default            | Description                      |
|---------------------|----------|--------------------|----------------------------------|
| `GROQ_API_KEY`      | Yes      | —                  | Your Groq API key                |
| `API_KEY`           | Yes      | `dev-secret-key`   | Auth key for /classify calls     |
| `EMAIL_CATEGORIES`  | No       | See defaults below | Comma-separated category list    |

### Default categories

`order_inquiry`, `quote_request`, `shipping_update`, `product_complaint`, `return_or_refund`, `billing_dispute`, `technical_support`, `sales_lead`, `general_inquiry`, `spam_or_irrelevant`

Override per client:
```bash
EMAIL_CATEGORIES=intake,billing,scheduling,prescription,general
```

---

## Docker

```bash
cp .env.example .env
# add GROQ_API_KEY and API_KEY

docker compose up --build
```