# CLAUDE.md

This file provides guidance to Claude Code (claude.ai/code) when working with code in this repository.

## Project Overview

Canadian personal tax filing agent (T1 return) for Ontario residents. Three-tier architecture: Next.js frontend, Convex (database/file storage/real-time), and Python FastAPI microservice (tax calculations/PDF generation).

## Commands

### Frontend (from `frontend/`)
```bash
npm run dev        # Start Next.js dev server
npm run build      # Production build
npm run lint       # ESLint
```

### Backend (from `backend/`)
```bash
uvicorn api.main:app --reload                    # Start FastAPI dev server
python3 -m unittest discover -s tests -q         # Run all tests
python3 -m unittest tests.test_calculator -v      # Run single test file
```

### Convex
```bash
npx convex dev     # Start Convex dev (from frontend/)
npx convex deploy  # Deploy Convex (from frontend/)
```

## Architecture

### Data Flow
All state lives in Convex. The Python service is stateless — it receives income/deductions JSON, computes, and returns results. Convex actions are the bridge: they call Claude API for document parsing and the Python service for tax calculations.

```
Browser → Convex (mutations/queries) → Convex Actions → Claude API (document parsing)
                                                      → Python FastAPI (/calculate, /generate-t1)
```

### Frontend (`frontend/`)
- **Next.js 15** with App Router, React 19, Tailwind CSS 3
- Convex React hooks for real-time data binding
- `convex/schema.ts` — single source of truth for all tables: `users`, `taxReturns`, `incomeSources`, `deductions`, `documents`, `taxCalculations`, `chatMessages`
- `convex/actions.ts` — server-side actions (stub implementations awaiting integration): `parseDocument`, `calculateTax`, `generateT1`, `chatWithAssistant`
- Mutations/queries split by domain: `returns.ts`, `income.ts`, `deductions.ts`, `documents.ts`, `calculations.ts`, `chat.ts`

### Backend (`backend/`)
- **Python FastAPI** microservice, no database — purely computational
- `engine/calculator.py` — core tax calculation engine using `Decimal` for monetary precision. Entry point: `calculate_tax(payload)` takes income_sources + deductions dict, returns full tax breakdown
- `tax_rules/` — YAML configs for 2025 federal and Ontario tax brackets, CPP/EI rates, RRSP rules, self-employment rules, home office rules, Ontario surtax/health premium
- Tax rules are config-driven: add a new year by creating new YAML files, no code changes needed

### Tax Calculation Engine (`backend/engine/calculator.py`)
- All monetary math uses `Decimal` with `ROUND_HALF_UP` — never use `float` for intermediate calculations
- `_progressive_tax()` handles bracket-based tax computation (used for both federal and Ontario)
- Income extraction handles both named keys (`employmentIncome`) and CRA box numbers (`boxes: [{boxNumber: "14", amount: ...}]`)
- Self-employment: computes T2125 net income (revenue - eligible expenses), self-employed CPP (both halves)
- RRSP deduction is capped by: annual limit, 18% of earned income, and user-provided contribution room
- Home office supports simplified ($2/day, max $500) and detailed (workspace % of allowed expense categories) methods

## Key Conventions

- Convex table references use `v.id("tableName")` — foreign keys are type-safe
- Income source types: `"T4"`, `"T4A"`, `"T5"`, `"T3"`, `"selfEmployment"`
- Document status lifecycle: `uploaded` → `parsing` → `parsed` → `verified`
- Tax return status lifecycle: `draft` → `review` → `complete`
- Backend tests use `unittest` (not pytest) — run from `backend/` directory so module imports resolve correctly
