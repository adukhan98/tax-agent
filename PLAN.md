# Canadian Tax Filing Agent - Implementation Plan

## Context

Build a web app that makes filing Canadian personal taxes (T1 return) as easy as possible. The user has both employment (T4) and self-employment (content/creative) income in Ontario, with RRSP contributions and home office expenses. The app should accept document uploads (PDFs/images) and manual entry, use Claude API for intelligent document parsing, apply config-driven tax rules, and produce a completed T1 General return.

**Architecture:** Next.js frontend + Convex (database, file storage, real-time sync) + Python FastAPI microservice (tax calculations, PDF generation). Cloud-deployed.

---

## Architecture Overview

```
┌──────────────────────┐     ┌─────────────────┐
│   Next.js Frontend    │────▶│     Convex       │
│   (React + Tailwind)  │◀────│                 │
│                       │     │  - Database      │
│  - Document upload    │     │  - File storage  │
│  - Manual entry forms │     │  - Auth          │
│  - Tax summary view   │     │  - Real-time     │
│  - T1 preview/export  │     │  - Actions       │
│  - Step-by-step flow  │     │  (call Python    │
│  - AI chat sidebar    │     │   service &      │
│                       │     │   Claude API)    │
└──────────────────────┘     └────────┬────────┘
                                      │
                              ┌───────▼────────┐
                              │ Python FastAPI  │
                              │ Microservice    │
                              │                 │
                              │ - Tax calc      │
                              │   engine        │
                              │ - T1 PDF gen    │
                              │ - Config-driven │
                              │   tax rules     │
                              └────────────────┘
```

**Key architectural decisions:**
- **Convex** handles database, file storage (uploaded documents), auth, and real-time updates. Convex actions call Claude API for document parsing and the Python service for calculations.
- **Python microservice** handles only tax calculations and PDF generation (where Python excels — decimal precision, reportlab/fpdf2).
- **Next.js** is the frontend with Tailwind CSS, using Convex React hooks for real-time data binding.

---

## Current Status (as of February 16, 2026)

### Completed
- Step 1: Project scaffolding (`frontend/`, `backend/`, root docs)
- Step 2: Convex schema + core mutations/queries + action stubs
- Step 3: Config-driven tax engine with YAML rules + backend unit tests
- Step 5: FastAPI endpoints implemented (`/health`, `/calculate`, `/generate-t1`)

### Partially Completed
- Step 8: T1 PDF generation started with a draft PDF generator (`backend/services/t1_generator.py`)
  - Full CRA-style form/schedule rendering still pending

### Not Started
- Step 4: Document parsing via Claude in Convex actions
- Step 6: Frontend filing flow pages/components
- Step 7: AI chat assistant workflow
- Step 9: Deployment setup

### Environment Tasks Completed
- Installed frontend and backend dependencies
- Ran backend and frontend locally and verified:
  - Backend: `/health`, `/calculate`, `/generate-t1`
  - Frontend: app boots successfully with `ConvexProvider` + `.env.local`
- Ran Convex codegen successfully and generated `_generated` bindings
- Deployed Convex schema/functions and applied indexes to deployment

---

## Step 1: Project Scaffolding

**Structure:**
```
/tax-agent
├── frontend/              # Next.js app
│   ├── app/               # App Router pages
│   ├── components/        # React components
│   ├── convex/            # Convex schema, functions, actions
│   └── package.json
├── backend/               # Python FastAPI microservice
│   ├── engine/            # Tax calculation engine
│   ├── services/          # PDF generation
│   ├── tax_rules/         # YAML config files
│   ├── api/               # FastAPI routes
│   └── requirements.txt
└── README.md
```

**Frontend dependencies:** next, react, convex, tailwindcss, @radix-ui (for accessible UI primitives), lucide-react (icons)

**Backend dependencies:** fastapi, uvicorn, anthropic, fpdf2, pyyaml, pydantic, python-decimal

## Step 2: Convex Schema & Functions

**Convex tables (`frontend/convex/schema.ts`):**
- `users` — name, email
- `taxReturns` — userId, taxYear (2025), status ("draft" | "review" | "complete"), createdAt
- `incomeSources` — returnId, type ("T4" | "T4A" | "T5" | "T3" | "selfEmployment"), data (object with box numbers/amounts), documentId (optional ref)
- `deductions` — returnId, type ("rrsp" | "homeOffice" | "donations" | "medical" | etc), amount, details (object)
- `documents` — returnId, storageId (Convex file storage ref), filename, parsedData (object), status ("uploaded" | "parsing" | "parsed" | "verified")
- `taxCalculations` — returnId, federalTax, provincialTax, totalIncome, totalDeductions, credits, refundOrOwing, breakdown (object)
- `chatMessages` — returnId, role ("user" | "assistant"), content, createdAt

**Convex mutations:** createReturn, addIncome, updateIncome, addDeduction, updateDeduction, updateDocumentParsedData, saveChatMessage

**Convex queries:** getReturn, getIncomeByReturn, getDeductionsByReturn, getDocumentsByReturn, getCalculation, getChatHistory

**Convex actions (server-side, can call external APIs):**
- `parseDocument` — Downloads file from Convex storage → sends to Claude API (vision) → saves parsed data to document record
- `calculateTax` — Gathers all income/deductions → calls Python microservice `/calculate` endpoint → saves result
- `generateT1` — Calls Python microservice `/generate-t1` endpoint → stores resulting PDF in Convex file storage
- `chatWithAssistant` — Gathers return context → calls Claude API with tax knowledge system prompt → streams response

## Step 3: Tax Rules Engine (Config-Driven, Python)

**`/backend/tax_rules/2025_federal.yaml`:**
- Federal tax brackets (15%, 20.5%, 26%, 29%, 33%)
- Basic personal amount ($16,129 for 2025)
- CPP2 and EI maximums and rates
- RRSP deduction rules
- Self-employment deduction categories (T2125)
- Home office expense rules (simplified method: $2/day up to $500, detailed method)
- Common non-refundable credits

**`/backend/tax_rules/2025_ontario.yaml`:**
- Ontario tax brackets (5.05%, 9.15%, 11.16%, 12.16%, 13.16%)
- Ontario surtax thresholds
- Ontario Health Premium brackets
- Provincial credits

**`/backend/engine/calculator.py`:**
- Loads rules from YAML config
- Computes total income (T4 employment + self-employment net + investment)
- Self-employment: revenue minus eligible expenses (T2125 categories)
- Applies deductions (RRSP, self-employment CPP)
- Calculates federal tax on taxable income using brackets
- Calculates Ontario provincial tax using brackets + surtax + health premium
- Applies non-refundable credits (basic personal, CPP, EI)
- Computes net tax owing or refund
- Returns full breakdown as JSON

## Step 4: Document Parsing (Claude API via Convex Actions)

**`frontend/convex/actions/parseDocument.ts`:**
- Triggered when user uploads a document
- Downloads file bytes from Convex file storage
- Calls Claude API with vision (claude-sonnet for cost efficiency on parsing)
- Prompt: "Extract all fields from this Canadian tax document. Return JSON with: documentType, boxes (array of {boxNumber, label, amount})"
- Saves structured parsed data to the document record
- Frontend reactively shows parsed results for user verification/editing

**Supported documents:** T4, T4A, T5, T3, RRSP contribution receipts, donation receipts, home office receipts

## Step 5: Python Microservice API

**FastAPI endpoints (`/backend/api/`):**

| Method | Endpoint | Purpose |
|--------|----------|---------|
| POST | `/calculate` | Accepts income + deductions JSON, returns full tax calculation |
| POST | `/generate-t1` | Accepts calculation data, returns T1 PDF bytes |
| GET | `/health` | Health check |

This service is stateless — it receives data, computes, and returns results. All state lives in Convex.

## Step 6: Frontend — Step-by-Step Tax Filing Flow

**Pages (Next.js App Router):**

1. **`/` — Dashboard**
   - "Start 2025 Tax Return" button or continue existing draft
   - Shows status of in-progress returns

2. **`/return/[id]/income` — Income Entry**
   - Drag & drop document upload area (files go to Convex storage)
   - Real-time display of AI-parsed results as documents are processed
   - Editable fields for each parsed slip (user can correct AI mistakes)
   - Manual entry forms for T4, T4A, T5, T3
   - Self-employment section: business revenue, expense categories (supplies, software, subscriptions, etc.)

3. **`/return/[id]/deductions` — Deductions & Credits**
   - RRSP contributions (with contribution room input)
   - Home office expenses (toggle between simplified/detailed method, calculator)
   - Donation receipts (upload or manual)
   - Other eligible deductions

4. **`/return/[id]/review` — Review & Calculate**
   - Summary of all income and deductions
   - "Calculate" button triggers Convex action → Python service
   - Real-time display of: total income, taxable income, federal tax, Ontario tax, credits, CPP/EI, refund or owing
   - AI optimization suggestions ("You could contribute $X more to RRSP to save $Y in taxes")

5. **`/return/[id]/generate` — Generate T1**
   - Preview T1 return
   - Download PDF button
   - Filing instructions (NETFILE compatible software list, or mailing address)

**Shared components:**
- `StepProgress` — visual progress bar across the 4 steps
- `DocumentUploader` — drag & drop with Convex file upload
- `SlipEditor` — editable table for parsed tax slip data
- `TaxChatSidebar` — AI chat panel available on all return pages
- `CurrencyInput` — formatted dollar input with proper decimal handling

## Step 7: AI Chat Assistant

**`frontend/convex/actions/chatWithAssistant.ts`:**
- System prompt includes: Canadian tax rules summary, user's current return data (income, deductions, calculation)
- User can ask questions like: "Can I claim my internet bill?", "Should I use simplified or detailed home office method?", "How much RRSP room do I have?"
- Chat history persisted in Convex `chatMessages` table
- Displayed as a slide-out sidebar on all return pages

## Step 8: T1 PDF Generation (Python)

**`/backend/services/t1_generator.py`:**
- Uses fpdf2 to generate T1 General form
- Maps calculated values to T1 line numbers:
  - Line 10100: Employment income
  - Line 13500: Self-employment income (from T2125)
  - Line 12100: Investment income
  - Line 20800: RRSP deduction
  - Line 22900: Other deductions
  - Lines 30000-35000: Non-refundable credits
  - Line 43500: Total payable
  - Line 48200: Total income tax deducted
  - Line 48400: Refund / Line 48500: Balance owing
- Generates Schedule 1 (Federal Tax), ON428 (Ontario Tax), T2125 (Business Activities)
- Returns PDF bytes to Convex action, which stores in Convex file storage

## Step 9: Deployment

- **Frontend + Convex:** Deploy Next.js to Vercel, Convex auto-deploys with `npx convex deploy`
- **Python microservice:** Deploy to Railway or Render (Dockerfile)
- **Environment variables:** `ANTHROPIC_API_KEY`, `CONVEX_URL`, Python service URL
- **Auth:** Convex Auth (supports email/password or OAuth) for user accounts

---

## Verification Plan

1. **Unit tests (Python)** — Tax calculation engine against hand-computed scenarios for all income types
2. **Convex function tests** — Test mutations, queries, and action logic
3. **Integration test** — Upload document → Claude parses → data saved → user edits → calculate → PDF generated
4. **Tax accuracy** — Compare calculations against Wealthsimple Tax for identical inputs (at least 3 test scenarios)
5. **PDF validation** — Verify T1 output has correct line numbers, amounts, and is readable

---

## Implementation Order

1. Project scaffolding — Next.js + Convex + Python FastAPI setup (Step 1)
2. Convex schema & basic mutations/queries (Step 2)
3. Tax rules YAML configs + Python calculation engine with unit tests (Step 3)
4. Python microservice API endpoints (Step 5)
5. Document parsing with Claude API via Convex actions (Step 4)
6. Frontend step-by-step flow with Convex data binding (Step 6)
7. AI chat assistant (Step 7)
8. T1 PDF generation (Step 8)
9. Deployment to Vercel + Convex + Railway (Step 9)
