# Tax Agent

Scaffold for a Canadian personal tax filing assistant using:
- `frontend/`: Next.js + Tailwind + Convex client/app code
- `backend/`: FastAPI microservice for tax calculations and T1 PDF generation

## Structure

- `/Users/adnaankhan/Documents/tax-agent/frontend`
- `/Users/adnaankhan/Documents/tax-agent/backend`

## Quick Start

### Frontend

```bash
cd frontend
export NEXT_PUBLIC_CONVEX_URL="https://<your-convex-deployment>.convex.cloud"
npm install
npm run dev
```

### Backend

```bash
cd backend
python -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
uvicorn api.main:app --reload
```

Health check: `GET http://127.0.0.1:8000/health`
Calculate: `POST http://127.0.0.1:8000/calculate`
Generate PDF: `POST http://127.0.0.1:8000/generate-t1`

## Notes

- Step 1 scaffolding is complete.
- Step 2 Convex schema and core mutations/queries are implemented in `/Users/adnaankhan/Documents/tax-agent/frontend/convex`.
- Step 3 tax rules and calculator engine are implemented in `/Users/adnaankhan/Documents/tax-agent/backend/tax_rules` and `/Users/adnaankhan/Documents/tax-agent/backend/engine/calculator.py`.
- Run backend unit tests with:

```bash
cd backend
python3 -m unittest discover -s tests -q
```
