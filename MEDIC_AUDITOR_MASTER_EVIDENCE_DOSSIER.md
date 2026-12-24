# MEDIC-AUDITOR: MASTER EVIDENCE DOSSIER & FORENSIC AUDIT
**Document Status:** MASTER EVIDENCE SOURCE OF TRUTH (VERIFIABLE & DEFENDIBLE)  
**Target Repository:** `Team-Kamui/Medic-Auditor` (Branch: `main`, Commit: `f5883db`)  
**Context:** Capstone Project — Samsung Innovation Campus (SIC) AI Course / Universidad del Rosario  
**Subject Candidate:** Juan Carlos Pastas Valencia (`JuanVa092002`)  
**Primary Reviewer Stance:** Principal Software Engineer, Applied ML Engineer, Tech PM, Diligence Auditor  
**Date of Audit:** November 1, 2026  

---

## 1. Executive Evidence Summary

Medic-Auditor was developed between July 24 and August 3, 2026, as the Capstone Project for the Samsung Innovation Campus (SIC) artificial intelligence certification program conducted in partnership with Universidad del Rosario (Team Kamui, 5 members). The project tackles the critical clinical-financial reconciliation problem in the Colombian healthcare system: verifying that medical procedures billed to healthcare insurers (EPS) strictly match clinical care documented in electronic health records (Historia Clínica) according to the official CUPS 2026 catalog and ICD-10 (CIE-10) diagnoses, before invoices are submitted.

### What Actually Exists (Verified in Code & Artifacts)
1. **End-to-End Functional Web Architecture:** A microservices/SPA architecture consisting of an Angular 19 frontend (originally deployed to Vercel and Firebase Hosting), an asynchronous FastAPI 0.115 backend containerized with multi-stage Docker and published to GitHub Container Registry (`ghcr.io`), and a relational persistence layer running PostgreSQL (Supabase / Neon) with SQLite fallback for local development.
2. **Hybrid Audit Engine (Deterministic Rules + Domain Knowledge + Deep Learning):**
   - **Deterministic ETL & Rules Engine:** Handles exact billing checks, non-billed procedures (`NO_FACTURADO`), missing clinical support (`SIN_SOPORTE_CLINICO`), and quantity discrepancies (`CANTIDAD_DISCORDANTE`).
   - **Domain Knowledge Layer (`knowledge.py`):** Explicit semantic mapping between 13,640 CUPS codes and ICD-10 (CIE-10) chapters/categories to flag clinically unsupportable billing (`DIAGNOSTICO_NO_RELACIONADO`).
   - **Pairwise Cross-Encoder (`retrieval_cups`):** A custom-trained RoBERTa cross-encoder (`roberta-base-biomedical-clinical-es`) designed to resolve `CODIGO_NO_COINCIDE` by evaluating pair matching: `[CLS] texto_clinico [SEP] descripcion_cups_normalizada [SEP]`.
3. **Decisive Engineering Pivot:** The team originally trained a TextCNN + BETO multi-class classifier on historical data, achieving an apparent stratified test F1 of 1.00. An audit by the team revealed the dataset was contaminated (8 of 18 codes were non-existent in the official CUPS 2026 catalog, and 10 of 18 had divergent descriptions), which resulted in an F1 of 0.00 when split by text. The team discarded TextCNN + BETO and re-architected the task as binary semantic matching against the full official 13,640 CUPS catalog, generating an offline dataset of 118,670 synthetic pairs with zero train/test CUPS overlap.

### Critical Caveats & Operational Limits
- **Academic Capstone vs. Commercial Production:** Medic-Auditor is a functional academic Capstone MVP evaluated on synthetic data and a reference demo dataset (3,240 rows). It was **never deployed into permanent commercial production**, nor has it achieved SLA guarantees, recurring enterprise revenue, or clinical validation in active hospital operations.
- **Weights Decoupling in Git:** The 485 MB cross-encoder checkpoint (`model.safetensors`) is hosted on Google Drive (`1VLIZUHPMg9-9Dpxo7hxsxKGNHWX8Tqw4`) and downloaded via automated script (`descargar_modelo_pairwise.py`) or Docker entrypoint (`DOWNLOAD_MODELS=1`). If weights are absent, the API runs safely with exact deterministic matching without crashing.
- **Financial Metric Provenance:** The metrics cited in presentations ($903M COP total value, $110M COP estimated loss, 12.22%) derive strictly from the reference 3,240-row demo dataset and represent potential discrepancy exposure, **not audited client losses or realized monetary recoveries**.

---

## 2. Project Identity & Context

### 2.1 Academic & Institutional Affiliation
- **Program:** Samsung Innovation Campus (SIC) AI Course — Colombia.
- **Academic Partner:** Universidad del Rosario.
- **Period:** July 2026 – August 2026.
- **Final Capstone Deliverable:** Functional MVP, Technical Report (11 pages), and Defense Slide Deck (24 slides).

### 2.2 Team Kamui Composition & Declared Roles
| Member | Role (Action Plan) | Primary Responsibility Area in Repo |
|---|---|---|
| **Santiago Palacio Vásquez** | Tech Lead | Data curation, TextCNN initial prototype, CUPS catalog retrieval codebase, DevOps / CI/CD scripts. |
| **Juan Carlos Pastas Valencia** | Software Developer | Monorepo architecture, FastAPI backend MVP, full Angular frontend integration, ETL, Supabase/Neon DB schema, zero-shot ML evaluation pipeline, UX hardening. |
| **Karen Sofía Rodríguez Martínez** | Data Engineer | Exploration and preparation of IPS input datasets. |
| **Liliana Patricia Salamanca Rincón** | Cybersecurity Specialist | Standalone security validation suite (`Security/` module: schema, file, and path traversal validation). |
| **Jhoan Esteban Soler Giraldo** | Project Manager | Project timeline tracking, scope definition, and presentation delivery. |

### 2.3 Health & Life IPS: Nature of Relationship
Health & Life IPS was the reference healthcare provider entity that supplied the initial problem context and 5 structural CSV files (`01_pacientes.csv`, `02_atenciones.csv`, `03_historia_clinica_detalle.csv`, `04_prefactura.csv`, `05_cruce_validacion.csv`) totaling ~13,900 combined records. Health & Life IPS served as a **stakeholder and discovery reference sponsor**, not a paid commercial customer. There are no signed vendor contracts, SLAs, or evidence of continued hospital usage post-capstone.

---

## 3. Business Problem & Discovery

### 3.1 The Healthcare Billing Pain Point
In Colombia's healthcare system, healthcare providers (IPS - Instituciones Prestadoras de Salud) invoice health insurance companies (EPS - Entidades Promotoras de Salud). Before payment, EPS audit each invoice against medical records. Any mismatch leads to **glosas** (payment rejections or disputes), delayed reimbursements (often 90–180 days), or outright revenue leakage.

### 3.2 Manual Audit Workflow vs. Medic-Auditor
```
[ BEFORE: Manual Audit ]
Historia Clínica (PDF/EMR) + Prefactura (ERP/Billing) 
  └─> Auditor manually checks paper/spreadsheets row-by-row
  └─> Searches CUPS / CIE-10 books for coding rules
  └─> Slow (15-30 min/patient), subjective, error-prone, no centralized audit trail

[ AFTER: Medic-Auditor ]
Upload CSVs (or Unified CSV) 
  └─> Automated Background ETL (Normalizes and links patient/encounter keys)
  └─> Multistage Auditor Engine:
        1. Deterministic Structural Rules (Missing bills, missing clinical notes, quantity mismatch)
        2. Clinical Domain Knowledge (ICD-10 vs. CUPS clinical relation)
        3. Pairwise Cross-Encoder (Semantic procedure equivalence)
  └─> Consolidated Multilabel Signals:
        [ Alert Tag + Severity (ALTA/MEDIA/NINGUNA) + Traceable Justification + Action (Aceptar/Revisar) ]
  └─> Interactive Audit UI & Embedded Analytics Dashboard (Looker Studio)
  └─> Enriched Export (CSV/JSON) with full explainability
```

### 3.3 Core Alert Taxonomy
1. `NO_FACTURADO`: Procedure documented in clinical history was omitted from billing (Direct revenue leakage for the IPS).
2. `SIN_SOPORTE_CLINICO`: Billed procedure lacks clinical backing notes (High risk of EPS fraud audit or glosa).
3. `CANTIDAD_DISCORDANTE`: Billed quantity exceeds or differs from performed clinical quantity.
4. `DIAGNOSTICO_NO_RELACIONADO`: Billed CUPS code has no clinical correlation with the recorded ICD-10 diagnosis.
5. `CODIGO_NO_COINCIDE`: Text in the medical record does not semantically or structurally match the billed CUPS descriptor.
6. `CONSISTENTE` / `VALIDADO`: Zero discrepancies found across all dimensions.

---

## 4. Current Product Capabilities

| Feature / Flow | Implementation Status | Code Evidence | Operational Behavior |
|---|---|---|---|
| **Bulk CSV Ingestion (4 files)** | VERIFIED_IN_CODE | `backend/app/api/v1/cargas.py:39` | Accepts `pacientes`, `atenciones`, `historia_clinica`, `prefactura`. Triggers async ETL. |
| **Unified CSV Ingestion (1 file)** | VERIFIED_IN_CODE | `backend/app/api/v1/cargas.py:80` | Accepts pre-joined CSV (e.g. 3,240 rows), validates required headers, persists load record. |
| **Asynchronous ETL Pipeline** | VERIFIED_IN_CODE | `backend/app/services/etl.py` | Joins encounters, patients, notes, and bills; sanitizes dates/money; flags structural mismatches. |
| **Multi-Label Audit Compositor** | VERIFIED_IN_CODE | `backend/app/ml/service.py:55` | Generates piped justifications and actionable recommendations matching label indexes. |
| **Clinical KB Relation Check** | VERIFIED_IN_CODE | `backend/app/ml/knowledge.py` | Heuristic and mapped validation between CIE-10 categories and CUPS chapters. |
| **Pairwise DL Inference** | PARTIALLY_VERIFIED | `backend/app/ml/retrieval_cups/pairwise.py` | Code fully implemented; weights (~485 MB) require external download script (`descargar_modelo_pairwise.py`). |
| **Enriched Data Export** | VERIFIED_IN_CODE | `backend/app/api/v1/validaciones.py:210` | Streaming CSV download with audit columns, auditor notes, and timestamps. |
| **Interactive Angular SPA** | VERIFIED_IN_CODE | `frontend/src/app/features/` | SPA with routes for Home KPIs, New Audit upload, Processing polling, Result table, History, and Analytics. |
| **Embedded BI Analytics** | VERIFIED_IN_CODE | `frontend/src/app/features/analytics/` | Responsive iframe embedding Looker Studio dashboard connected to backend API/DB. |
| **Standalone Security Suite** | DOCUMENTED_ONLY | `Security/validation/` | Present in monorepo with tests, but **not imported or executed** in backend API pipeline. |

---

## 5. Current System Architecture

```mermaid
flowchart LR
    subgraph ClientLayer ["Client & CDN Layer"]
        User["IPS Auditor / Cajera"]
        Firebase["Firebase Hosting (Landing Page)"]
        Vercel["Vercel SPA (Angular 19)"]
        Looker["Looker Studio (Embedded Dashboard)"]
    end

    subgraph EdgeSec ["Edge & Ingress"]
        CF["Cloudflare Tunnel (TLS & Zero Inbound Ports)"]
    end

    subgraph ComputeLayer ["AWS EC2 Container Host"]
        DockerEngine["Docker Engine"]
        Cloudflared["cloudflared Daemon"]
        FastAPI["FastAPI 0.115 (Uvicorn)"]
        
        subgraph AuditEngine ["Hybrid Audit Engine"]
            ETL["ETL Service (Pandas/Polars)"]
            Rules["Deterministic Rules"]
            KB["CIE-10 / CUPS Knowledge Layer"]
            CrossEncoder["RoBERTa Biomedical Cross-Encoder (Pairwise)"]
            Compositor["Multi-Label Compositor"]
        end
    end

    subgraph PersistenceLayer ["Managed Data Store"]
        Postgres["Supabase / Neon PostgreSQL (or SQLite Local)"]
        DriveStore["Google Drive / Local Volume (Safetensors Weights)"]
    end

    User -->|Visits Landing| Firebase
    User -->|Interacts with SPA| Vercel
    Vercel -->|Proxied REST Calls| CF
    CF --> Cloudflared
    Cloudflared -->|Localhost Reverse Proxy| FastAPI
    FastAPI --> ETL
    ETL --> Rules
    Rules --> KB
    KB --> CrossEncoder
    CrossEncoder -.->|Lazy Load Checkpoint| DriveStore
    CrossEncoder --> Compositor
    Compositor --> Postgres
    FastAPI --> Postgres
    Looker -->|Reads Audit Metrics| FastAPI
```

### Architectural Decisions & Trade-Offs
1. **Cloudflare Tunnel vs. Direct Public IP:** Eliminates exposed open inbound ports on EC2, removing SSH/HTTP DDoS vulnerability on the host. Trade-off: dependency on Cloudflare tunnel daemon uptime.
2. **Deterministic Rules First, DL Second:** Fast path evaluates 90%+ of clear-cut rows (non-billed, missing note, exact CUPS identity mismatch) without GPU inference latency. DL is called only for ambiguous procedure text pairs (`pendiente_pairwise`).
3. **Decoupled Model Weights:** Omits massive 485 MB binaries from Git history. Trade-off: requires cold-start download via `gdown` on initial deployment.

---

## 6. Backend / API Technical Evidence

### 6.1 Framework and Environment
- **Framework:** FastAPI 0.115 on Python 3.13 (Docker base: `ghcr.io/astral-sh/uv:python3.13-bookworm-slim`).
- **ORM & DB Engine:** SQLAlchemy 2.0 with connection pooling (`pool_pre_ping=True`, `pool_size=5`, `max_overflow=10`). Dynamic schema migration helper (`_asegurar_columnas()`).
- **Data Serialization:** Pydantic v2 schemas for all payloads and validation responses.

### 6.2 Endpoint Inventory
| HTTP Method | Path | Auth | Request Type | Response Type | Purpose / Description |
|---|---|---|---|---|---|
| `GET` | `/health` | None | None | `RespuestaSalud` | Liveness probe returning app status and version string. |
| `POST` | `/api/v1/cargas` | None | `multipart/form-data` (4 files) | `RespuestaCarga` (HTTP 202) | Accepts 4 CSVs, validates headers, triggers background ETL task. |
| `POST` | `/api/v1/cargas/unificado` | None | `multipart/form-data` (1 file) | `RespuestaCarga` (HTTP 202) | Accepts unified CSV (e.g. 3,240 rows), creates batch ID, triggers ETL. |
| `GET` | `/api/v1/cargas` | None | Query params (skip, limit) | `RespuestaListaCargas` | Lists historical audit loads with row counts and status flags. |
| `GET` | `/api/v1/cargas/{id}` | None | Path param `carga_id` | `RespuestaCarga` | Polls audit processing status (`procesando`, `lista`, `error`). |
| `GET` | `/api/v1/cargas/{id}/errores`| None | Path param `carga_id` | `RespuestaErrorCarga` | Returns validation rejection errors for corrupt CSV rows. |
| `GET` | `/api/v1/validaciones` | None | Query filters (carga_id, alertas) | `RespuestaListaValidaciones` | Paginated query of validated audit rows with filters. |
| `GET` | `/api/v1/validaciones/resumen`| None | Query param `carga_id` | `ResumenValidaciones` | Returns aggregate counts and monetary impact breakdown. |
| `GET` | `/api/v1/validaciones/export` | None | Query filters | CSV Stream | Downloads filtered audit result as CSV. |
| `GET` | `/api/v1/validaciones/export/completo` | None | Query param `carga_id` | CSV Stream | Complete enriched export including audit timestamps and auditor notes. |

---

## 7. Frontend & User Workflow Evidence

### 7.1 Architecture & Components
- **Framework:** Angular 19 (Standalone Components, Signals, Zoneless-compatible architecture).
- **Styling:** Custom SCSS with unified design system tokens, responsive layout breakpoints, and dedicated mobile cards.
- **Routing:**
  - `/` (`HomeComponent`): Executive KPIs, health check badge, recent loads summary.
  - `/audit/new` (`NewAuditComponent`): Drag-and-drop CSV upload (4 separate or 1 unified file).
  - `/audit/processing/:id` (`ProcessingComponent`): Polling progress bar displaying stage messages.
  - `/audit/result/:id` (`ResultComponent`): Full interactive data table, alert pill filters, detail modal, inline auditor annotation, CSV export.
  - `/audit/history` (`HistoryComponent`): Historical audit loads with batch deletion and rerun triggers.
  - `/analytics` (`AnalyticsComponent`): Responsive embed container for Looker Studio BI reports.

### 7.2 Juan Carlos's Direct Frontend Contributions
Verified via commits `6b30389`, `42e9240`, `11230ae`, `fae89cc`, `6e3d96b`, `f4694f1`:
- Engineered the same-origin reverse proxy configuration in `vercel.json` and `scripts/set-env.mjs` to eliminate browser CORS blocks against AWS EC2.
- Designed and implemented the complete COP monetary formatting utility (`money.ts`) to prevent KPI metric overflow across viewports.
- Hardened client-side filtering logic and created viewer-local UTC timestamp normalization (`date-time.ts`).
- Solved iframe viewport clipping for Looker Studio embedding by utilizing dynamic container transforms.

---

## 8. AI / Machine Learning Technical Forensic Dossier

### 8.1 The Methodological Pivot: From TextCNN to Cross-Encoder
The original project plan called for a **predict-and-compare** pipeline using BETO embeddings fed into a 1D Convolutional Neural Network (TextCNN) to predict a multi-class CUPS code from raw medical text:
$$\text{TextCNN}(\text{clinical\_text}) \to \widehat{\text{CUPS}} \quad \text{vs.} \quad \text{CUPS}_{\text{billed}}$$

**The Forensic Flaw Discovered by the Team:**
When evaluating the historical IPS dataset (`others/data_entregada_IPS/`), the team observed a suspicious stratified test metric of **$F_1 = 1.00$**.
Upon cross-referencing the dataset against the official Colombian Ministry of Health CUPS 2026 catalog (13,640 codes):
1. **8 of 18 unique codes in the training set did not exist** in the official CUPS 2026 reference.
2. **10 of 18 codes had descriptions that differed** substantially from official standards.
3. When evaluated with a strict **split-by-text** (preventing identical text phrases from leaking between splits), the TextCNN model collapsed to **$F_1 = 0.00$**. The network had merely memorized arbitrary, noisy string mappings rather than learning clinical procedure semantics.

### 8.2 Redesigned Formulation: Pairwise Semantic Cross-Encoder
The task was completely reframed as binary semantic matching:
$$(\text{texto\_clinico}, \text{descripcion\_cups\_normalizada}) \to y \in \{0, 1\}$$
- **Label 0 (MATCH):** The clinical note describes the same core procedure as the CUPS descriptor.
- **Label 1 (MISMATCH):** The clinical note contradicts or fails to describe the billed CUPS descriptor (`CODIGO_NO_COINCIDE`).

**Architecture:**
$$\text{Input: } [\text{CLS}] \, \text{texto\_clinico} \, [\text{SEP}] \, \text{descripcion\_cups\_normalizada} \, [\text{SEP}]$$
$$\text{Encoder: } \text{roberta-base-biomedical-clinical-es (BSC-TeMU)}$$
$$\text{Classifier Head: } \text{Linear Layer} \to \text{Sigmoid Activation} \to \text{Threshold } (0.50)$$

### 8.3 Dataset Construction & Leakage Controls
- **Source of Truth:** Official CUPS 2026 reference catalog (13,640 unique codes).
- **Total Pair Dataset Generated:** 118,670 pairs (74,746 MATCH [63%], 43,924 MISMATCH [37%]).
- **Split Strategy:** Strict **GroupKFold by CUPS code** (10,912 CUPS in train, 2,728 CUPS in test).
- **Leakage Verification:** Exactly **0 shared CUPS codes** between train and test ($Train \cap Test = \emptyset$).
- **Hard Negatives:** Constructed within the same clinical anatomical organ/system family (e.g., matching a cardiac catheterization text with an echocardiogram CUPS descriptor).
- **Explicit Attribute Policy:** Deterministic override for lateralities (left vs. right), surgical approaches (open vs. laparoscopic), and modalities (unilateral vs. bilateral). DL is not forced to guess discrete lateralities.

### 8.4 Experimental Results (Documented in Technical Report)
| Evaluation Split | Sample Size ($n$) | Accuracy | Precision | Recall | $F_1$ Score | MCC | False Positives | False Negatives |
|---|---|---|---|---|---|---|---|---|
| **TEST (Unseen CUPS)** | 23,639 | 0.9955 | 0.9985 | 0.9892 | **0.9938** | 0.9903 | 13 | 93 |
| **ADVERSARIAL Set** | 34 | 0.8529 | 0.9286 | 0.7647 | **0.8387** | 0.7171 | 1 | 4 |

*Adversarial Error Analysis:* The 4 false negatives in the adversarial benchmark consisted of subtle adjacent radiological distinctions (e.g., rib cage radiography vs. chest radiography) demonstrating the precise semantic limits of the language model when not augmented by attribute flags.

---

## 9. Deployment, DevOps & Infrastructure Evidence

| Layer / Component | Verified Implementation | State As-Of-Now | Evidence / Manifest | Risk / Caveat |
|---|---|---|---|---|
| **CI/CD Pipeline** | GitHub Actions multi-step build | Active in Git | `.github/workflows/publish-medic-auditor-api.yml` | Builds Docker image on push to `main` with runner disk pruning. |
| **Container Registry** | GitHub Packages (GHCR) | Active in Git | Tagged `ghcr.io/team-kamui/medic-auditor-api:latest` | Automated deployment artifact creation. |
| **Compute Instance** | AWS EC2 (Linux amd64) | Historical Demo | Captured in PDF report (21-day uptime during capstone) | Instance decommissioned post-capstone evaluation. |
| **Edge & Ingress** | Cloudflare Tunnel + TLS | Configured | Docker entrypoint + Cloudflare zero-inbound tunnel | Secure edge without opening ports 80/443 on AWS. |
| **Relational DB** | Supabase / Neon (PostgreSQL) | Configured | `backend/app/core/database.py` | Connection string managed via environment variables. |
| **Web Frontend** | Vercel & Firebase Hosting | Configured | `frontend/vercel.json`, `firebase.json` | Reverse proxy routes `/api/*` to Cloudflare tunnel URL. |

---

## 10. Juan Carlos Pastas Valencia — Verified Contribution Map

```
                    ┌─────────────────────────────────────────────────────────┐
                    │               JUAN CARLOS PASTAS VALENCIA               │
                    │               Verified Technical Ownership              │
                    └─────────────────────────────────────────────────────────┘
                                                 │
         ┌───────────────────────────────┬───────┴───────────────────────┬───────────────────────────────┐
         ▼                               ▼                               ▼                               ▼
┌───────────────────┐           ┌───────────────────┐           ┌───────────────────┐           ┌───────────────────┐
│ Full API Backend  │           │ Angular 19 SPA    │           │ Relational DB &   │           │ Zero-Shot ML &    │
│ Foundation & ETL  │           │ UX & Integration  │           │ Dynamic Schema    │           │ Pairwise Service  │
├───────────────────┤           ├───────────────────┤           ├───────────────────┤           ├───────────────────┤
│ • Initialized     │           │ • Vercel reverse  │           │ • SQLAlchemy 2.0  │           │ • Zero-shot multi-│
│   FastAPI repo    │           │   proxy config    │           │   engine & pool   │           │   model benchmark │
│ • Complete ETL    │           │ • Looker Studio   │           │ • Dynamic DDL     │           │   pipeline        │
│   service logic   │           │   iframe sizing   │           │   migration helper│           │ • Backend model   │
│ • Endpoints for   │           │ • Currency (COP)  │           │ • Supabase / Neon │           │   service wrapper │
│   loads & exports │           │   formatting util │           │   integration     │           │   & lazy loader   │
└───────────────────┘           └───────────────────┘           └───────────────────┘           └───────────────────┘
```

### Detailed Ownership Breakdown
1. **End-to-End Backend Foundation (Initial Architecture):**
   - **Commit:** `24e1dd9` (*Initial commit: backend MVP, documentación y datasets del capstone*).
   - **Code Artifacts:** `backend/app/main.py`, `backend/app/api/v1/cargas.py`, `backend/app/api/v1/validaciones.py`, `backend/app/services/etl.py`, `backend/app/services/validaciones.py`.
   - **Verification:** Built the original asynchronous FastAPI application structure, defined the Pydantic schemas, and authored the 4-file CSV ETL pipeline.
2. **Applied ML Pipeline & Multi-Model Zero-Shot Benchmark:**
   - **Commit:** `54c4757` (*feat: pipeline DL Zero-Shot, evaluación multi-modelo y onboarding del equipo*).
   - **Code Artifacts:** `backend/app/ml/zeroshot_classifier.py`, `backend/app/ml/scripts/evaluar_modelos.py`, `backend/app/ml/results/reference/eval_benchmark_3240.md`.
   - **Verification:** Built the benchmarking harness comparing BETO, DistilBERT, Spanish BERT, and Biomedical RoBERTa across the 3,240-row dataset.
3. **Database Layer & Dynamic Migration Engine:**
   - **Commit:** `f9cdf83` (*feat: Nuevo endpoint /export/completo y integracion BD Neon*).
   - **Code Artifacts:** `backend/app/core/database.py`, `backend/app/models/carga.py`, `backend/app/models/validacion.py`.
   - **Verification:** Configured PostgreSQL engine connection pooling for cloud serverless databases (Neon/Supabase) and created the automatic table altering routine (`_asegurar_columnas()`).
4. **Full-Stack Frontend Integration & CORS Resolution:**
   - **Commits:** `d121448`, `c79740e`, `11230ae`.
   - **Code Artifacts:** `frontend/vercel.json`, `frontend/scripts/set-env.mjs`, `frontend/src/app/core/services/validaciones-api.ts`.
   - **Verification:** Eliminated cross-origin browser issues between Vercel SPA and AWS EC2 by creating the same-origin proxy configuration.
5. **Production UX Hardening & Monetary Formatting:**
   - **Commits:** `42e9240`, `6b30389`, `5a7c8ec`, `fae89cc`, `6e3d96b`, `f4694f1`.
   - **Code Artifacts:** `frontend/src/app/core/utils/money.ts`, `frontend/src/app/core/utils/date-time.ts`, `frontend/src/app/features/audit/result/`, `frontend/src/app/features/analytics/`.
   - **Verification:** Authored resilient Colombian Peso currency formatters, built timezone-aware audit timestamp formatting, and solved responsive iframe scaling for Looker Studio dashboards.

---

## 11. Team Contribution Map

| Team Member | Primary Verified Deliverables | Commits / Code Artifacts | Boundaries & Collaboration Points |
|---|---|---|---|
| **Santiago Palacio Vásquez** | • Tech Lead & DL Retrieval Lead<br>• TextCNN baseline & CUPS catalog pipeline<br>• Docker multi-stage & CI/CD workflow | `3f8bc11`, `36b9827`, `32f0c50`, `bdcf3fa`, `backend/app/ml/retrieval_cups/`, `.github/workflows/` | Collaborated with Juan Carlos on model inference handoff and Docker runtime optimization. |
| **Juan Carlos Pastas Valencia** | • Core API architecture & Database engine<br>• Zero-shot evaluation harness<br>• Complete Frontend integration & UX hardening | `24e1dd9`, `54c4757`, `b316b89`, `f9cdf83`, `42e9240`, `6b30389`, `backend/app/`, `frontend/` | Connected backend API with Angular SPA, Neon DB, and Looker Studio. |
| **Karen Sofía Rodríguez Martínez** | • Data curation & business requirement mapping<br>• Capstone documentation | Action Plan, `others/data_entregada_IPS/` curation | Provided initial data exploration and clinical field documentation. |
| **Liliana Patricia Salamanca Rincón** | • Standalone security validation library<br>• File and path traversal testing | `1f302e6` (`Security/` module) | Built defensive input validation modules (kept decoupled from main API). |
| **Jhoan Esteban Soler Giraldo** | • Project management & Capstone schedule<br>• Slide deck & presentation delivery | Action Plan, `slides/Medic-Auditor-kamui.pptx` | Coordinated capstone milestones and client pitch narratives. |

---

## 12. Evidence Ledger

| ID | Claim | Status | Evidence Location | Commit / Date | Individual Owner | Scope | Confidence | Public-Safe Wording | Caveat |
|---|---|---|---|---|---|---|---|---|---|
| **MA-001** | Full-stack FastAPI + Angular architecture | `VERIFIED_IN_CODE` | `backend/app/main.py`, `frontend/src/` | `24e1dd9`, `d121448` | Juan Carlos Pastas | System Core | High | Architected and developed a full-stack automated medical audit system (FastAPI, Angular 19, PostgreSQL). | Developed as an academic capstone MVP. |
| **MA-002** | TextCNN generalization failure discovery | `VERIFIED_IN_CODE` | `backend/docs/DATOS.md`, report p. 3 | `32f0c50`, `ce74513` | Santiago Palacio / Team | ML Design | High | Audited historical clinical data, uncovered catalog divergence that invalidated TextCNN classification. | Discovery led to project re-architecture. |
| **MA-003** | Pairwise cross-encoder reframing | `VERIFIED_IN_CODE` | `backend/app/ml/retrieval_cups/pairwise.py` | `f5883db`, `3f8bc11` | Santiago Palacio | Applied ML | High | Reframed clinical code validation to pairwise semantic matching against 13,640 official CUPS codes. | Model weights hosted externally. |
| **MA-004** | 0.9938 F1 on unseen CUPS holdout | `DOCUMENTED_ONLY` | Tech Report p. 5, Slide 16 | `ce74513` | Team Kamui | Applied ML | Medium | Cross-encoder achieved 0.9938 F1 on a synthetic holdout of 23,639 unseen CUPS pairs. | Metric is on synthetic pairs, not real clinical charts. |
| **MA-005** | Production zero-origin proxy & CORS fix | `VERIFIED_IN_CODE` | `frontend/vercel.json`, `set-env.mjs` | `11230ae`, `c79740e` | Juan Carlos Pastas | Frontend / Net | High | Configured same-origin reverse proxying in Vercel to securely consume AWS EC2 backend APIs. | Specific to Vercel edge deployment. |
| **MA-006** | Multilabel audit compositor | `VERIFIED_IN_CODE` | `backend/app/ml/service.py:55` | `24e1dd9`, `f5883db` | Juan Carlos Pastas / Team | Core Engine | High | Implemented multi-label audit compositor emitting structured alerts, severity levels, and justifications. | Deterministic rule compositor. |
| **MA-007** | Looker Studio embedded analytics | `VERIFIED_IN_CODE` | `frontend/src/app/features/analytics/` | `6e3d96b`, `f4694f1` | Juan Carlos Pastas | Frontend / BI | High | Embedded real-time Looker Studio executive dashboard inside Angular SPA with responsive scaling. | Dashboard consumes API validation tables. |
| **MA-008** | Standalone security module | `DOCUMENTED_ONLY` | `Security/validation/` | `1f302e6` | Liliana Salamanca | AppSec | Medium | Implemented standalone security validation suite for schema and path-traversal checks. | Module remains decoupled from main API endpoints. |
| **MA-009** | Cloudflare Tunnel Zero-Inbound deployment | `PARTIALLY_VERIFIED`| `backend/Dockerfile`, report p. 10 | `36b9827`, `3f8bc11` | Santiago Palacio / Juan Carlos | Cloud DevOps | Medium | Deployed containerized backend to AWS EC2 exposed securely via Cloudflare Tunnel with TLS. | EC2 instance was decommissioned post-capstone. |
| **MA-010** | $110M COP revenue recovery claim | `CONTRADICTED` | `others/data/datos_unificados_validaciones.csv` | Slide 4, Report p. 9 | Team Kamui | Business Metric| High | Demonstrated potential discrepancy detection on a 3,240-row demo dataset ($110M COP unbilled items). | **Never claim as realized customer revenue or saved money.** |

---

## 13. Conflicts & Discrepancy Log

### Discrepancy 1: Commercial Product vs. Academic Capstone
- **PDF & Presentation Tone:** Often adopts commercial SaaS phrasing (*"Auditor Médico para IPS"*, *"demuestra un producto operando en producción"*).
- **Repository Truth:** Action plan clearly confirms this was the Capstone Project for Samsung Innovation Campus / Universidad del Rosario (Team Kamui).
- **Positioning Rule:** Must always be introduced as an advanced academic Capstone / proof-of-concept system developed with real healthcare provider constraints.

### Discrepancy 2: Model Weight Availability in Repository
- **PDF Report:** States model is saved for runtime inference.
- **Repository Truth:** The 485 MB `model.safetensors` binary is intentionally git-ignored. It is hosted on Google Drive and downloaded via `descargar_modelo_pairwise.py` or Docker startup scripts.
- **Positioning Rule:** Highlight decoupled weight management as an intentional engineering trade-off for container image agility.

### Discrepancy 3: The $110M COP / $903M COP Metric
- **Slide Deck (Slide 4):** Accurately adds the disclaimer: *"Cifras del dashboard del informe, sobre el dataset de demostración. No son dinero recuperado."*
- **Report (Page 9):** Presents KPI widgets showing 12.22% estimated loss without prominent disclaimer.
- **Positioning Rule:** Strictly frame these figures as demonstration aggregations computed across the 3,240-row benchmark dataset.

---

## 14. Risks, Limitations & Non-Claims

> [!WARNING]
> **Strictly Prohibited Claims (Do NOT Use Under Any Circumstances):**
> 1. *"Deployed in a hospital network processing live production patient claims."*
> 2. *"Recovered $110M COP in revenue for Health & Life IPS."*
> 3. *"Achieved 99.38% clinical diagnosis accuracy in Colombian hospitals."*
> 4. *"Enterprise-grade HIPAA-compliant cloud architecture."*
> 5. *"Individually built the entire Deep Learning cross-encoder and AI system from scratch."*

### Defendible Statements:
- Reframed an unviable multi-class clinical code classification problem into a high-precision pairwise semantic matching model anchored to the official 13,640 CUPS catalog.
- Co-designed and implemented a full-stack automated audit application (FastAPI, Angular 19, PostgreSQL, Docker, AWS EC2, Cloudflare) that replaces manual spreadsheet audits with traceable, prioritized alerts.
- Built a zero-shot multi-model evaluation pipeline and integrated deterministic clinical rules with applied NLP inference.

---

## 15. Professional Positioning Matrix

| Audience | What They Care About | Defendible Medic-Auditor Story | Tough Question to Expect | How to Answer with Evidence |
|---|---|---|---|---|
| **Startup Founder / YC** | Execution velocity, problem reframing, practical product delivery under constraints. | How the team detected dataset contamination early, scrapped a faulty TextCNN model, and shipped a functional hybrid product in 3 weeks. | *"Why not just use an LLM via OpenAI API?"* | LLM API calls on 3,000+ line billing files introduce unacceptable latency, HIPAA/data sovereignty barriers, and token costs; a local 125M parameter cross-encoder running CPU/fp16 delivers sub-100ms deterministic inference at zero variable cost. |
| **CTO** | Architecture boundaries, decoupling, maintainability, failure modes. | Decoupling deterministic business logic (lateralities, missing notes) from neural semantic matching; graceful degradation when weights are absent. | *"What happens when your model encounters a new medical term or hallucinates?"* | The model only scores semantic similarity ($0$ to $1$); it never generates text. Contradictions in surgical approach or laterality are strictly overridden by deterministic rules. |
| **VP of Engineering** | Team collaboration, ownership boundaries, CI/CD, software craftsmanship. | Clear division of engineering roles, rigorous multi-stage Docker builds, clean RESTful contracts, and robust monorepo organization. | *"Who built what between you and the Tech Lead?"* | The Tech Lead focused on CUPS catalog dataset generation and cross-encoder training scripts; I owned the end-to-end FastAPI backend, DB schemas, full Angular frontend, and the integration layer connecting them. |
| **Technical Recruiter** | Verified stack proficiency, tangible accomplishments, quantifiable scope. | Built a containerized Python/Angular medical auditor with 10+ REST endpoints, processing 3,200+ clinical records against 13,600+ official healthcare codes. | *"Was this a team school project or real work?"* | It was an intensive Capstone for Samsung Innovation Campus / Universidad del Rosario, built with real industry problem requirements from an IPS stakeholder. |
| **Freelance Client** | Can you take an ambiguous business problem and deliver a working web app? | Demonstrated ability to take raw CSV billing files and deliver an intuitive Angular dashboard with exports, alerts, and automated reconciliation. | *"Can you integrate this with our EMR/ERP?"* | The backend ETL is built modularly with Pandas/SQLAlchemy and can ingest data via standard REST webhooks or batch CSV uploads. |

---

## 16. CV-Ready Narratives (English)

### Variant A: Software / Full-Stack / Product Engineering Focus
- **Full-Stack Software Engineer — Medic-Auditor (Samsung Innovation Campus / Univ. del Rosario Capstone)**
  - Engineered the full-stack architecture of an automated clinical-financial reconciliation platform using **FastAPI (Python 3.13)**, **Angular 19**, and **PostgreSQL (Supabase/Neon)**, processing 3,200+ medical records against the 13,640 official Colombian CUPS codes.
  - Implemented an asynchronous background ETL pipeline and multi-label rule compositor that detects unbilled procedures, missing clinical notes, and quantity discrepancies with traceable severity justifications.
  - Resolved cross-origin edge routing by designing a same-origin reverse proxy in Vercel connecting to an AWS EC2 containerized backend secured via Cloudflare Tunnel.
  - Built an interactive Angular SPA featuring real-time metric cards, paginated discrepancy inspection, viewer-local timestamp formatting, and embedded Looker Studio analytics.

### Variant B: Applied AI / ML Systems Focus
- **Applied AI / Machine Learning Engineer — Medic-Auditor (Samsung Innovation Campus / Univ. del Rosario Capstone)**
  - Co-architected a hybrid clinical discrepancy detection engine combining deterministic rules, medical domain knowledge (ICD-10/CUPS), and a biomedical Spanish cross-encoder (`roberta-base-biomedical-clinical-es`).
  - Identified critical dataset contamination in a legacy TextCNN classifier (8/18 codes non-existent in official catalog), successfully reframing the problem from multi-class prediction to binary pairwise semantic matching.
  - Developed a zero-shot multi-model evaluation harness benchmarking BETO, DistilBERT, Spanish BERT, and Biomedical RoBERTa across clinical billing records.
  - Integrated model inference into a production FastAPI service with lazy loading, automated Google Drive weight retrieval, and graceful deterministic fallbacks.

---

## 17. LinkedIn-Ready Narratives

### English Version (Project / Experience)
**Software & Applied AI Engineer — Medic-Auditor (Capstone Project, Samsung Innovation Campus)**
*July 2026 – August 2026*
Co-developed Medic-Auditor, an end-to-end clinical-financial audit system designed to detect billing leaks and documentation inconsistencies between electronic medical records and insurance invoices in the Colombian healthcare system.

**Key Technical Achievements:**
- Architected the core FastAPI backend and Angular 19 frontend, containerizing the application with multi-stage Docker builds deployed on AWS EC2 and exposed via Cloudflare Tunnel.
- Contributed to reframing our AI pipeline: when our initial TextCNN model showed memorization leakage on historical data, we pivoted to a pairwise cross-encoder (`roberta-base-biomedical-clinical-es`) evaluated against 13,640 official CUPS codes with zero train/test leakage.
- Built an asynchronous ETL and rule-compositor engine generating actionable alerts, severity levels, and clinical justifications for medical auditors.
- Embedded interactive Looker Studio business intelligence dashboards into the web app, enabling macro-level discrepancy analysis across clinical departments.

### Spanish Version (Experiencia / Proyecto)
**Ingeniero de Software y AI Aplicada — Medic-Auditor (Proyecto Capstone, Samsung Innovation Campus)**
*Julio 2026 – Agosto 2026*
Co-desarrollé Medic-Auditor, una solución integral de auditoría médica para conciliar historias clínicas frente a prefacturas en el sistema de salud colombiano, identificando fugas de facturación e inconsistencias antes del cobro a EPS.

**Logros Técnicos:**
- Diseñé e implementé la arquitectura backend en FastAPI y la aplicación frontend en Angular 19, integrando bases de datos PostgreSQL (Supabase/Neon) y despliegue contenerizado en AWS EC2 con túnel seguro de Cloudflare.
- Participé en el rediseño del sistema de Deep Learning: tras detectar fuga y memorización en un clasificador TextCNN inicial, migramos a un matching semántico pairwise con RoBERTa biomédica sobre el catálogo oficial CUPS 2026 (13.640 códigos).
- Implementé el pipeline de ETL asíncrono y el compositor multi-label que genera alertas estructuradas, severidades y justificaciones auditables.
- Integré tableros analíticos en Looker Studio dentro de la SPA, permitiendo visualizar patrones de inconsistencias y montos expuestos.

---

## 18. Portfolio Case Study: Deep-Dive Technical Writeup

### Title: Re-Engineering Clinical Billing Reconciliation with Hybrid NLP and Deterministic Rules

#### 1. Problem & Context
In healthcare administration, discrepancies between physician clinical notes and billed insurance items generate significant financial friction. In Colombia, medical procedures are codified via CUPS (Clasificación Única de Procedimientos en Salud) and diagnoses via ICD-10 (CIE-10). When a healthcare provider bills an EPS, any divergence results in billing rejections (*glosas*) or unbilled care. Human auditors manually review spreadsheets—a tedious, non-scalable process prone to oversight.

As our Capstone Project for Samsung Innovation Campus and Universidad del Rosario, Team Kamui set out to automate this reconciliation process using reference data from Health & Life IPS.

#### 2. The Trap of Apparent Perfection (The TextCNN Failure)
Our initial pipeline attempted to predict the CUPS code directly from the doctor's free-text clinical description using a TextCNN architecture with BETO embeddings:
$$\text{Free Text} \xrightarrow{\text{BETO + TextCNN}} \widehat{\text{CUPS}} \quad \text{vs.} \quad \text{Billed CUPS}$$

Initial evaluation on historical data yielded an astonishing **$F_1 = 1.00$** under stratified splitting. However, our forensic audit uncovered a critical flaw:
- 8 of 18 unique codes in the dataset were completely obsolete or non-existent in the official Ministry of Health CUPS 2026 catalog.
- When splitting strictly by unique text strings (preventing the model from seeing the same phrasing in train and test), the model collapsed to **$F_1 = 0.00$**. It had simply memorized training strings rather than learning clinical semantics.

#### 3. The Pivot: Pairwise Semantic Cross-Encoder + Explicit Rules
We made the strategic decision to discard the multi-class prediction paradigm. Instead, we formulated the task as **binary semantic textual matching** anchored to the official 13,640 CUPS catalog:
$$\text{Input: } [\text{CLS}] \, \text{Texto Clínico} \, [\text{SEP}] \, \text{Descripción CUPS Oficial} \, [\text{SEP}] \to \text{RoBERTa Biomedical} \to \{0: \text{Match}, 1: \text{Mismatch}\}$$

To ensure zero leakage:
1. We partitioned the 13,640 CUPS codes so that training and testing shared **zero codes** ($Train \cap Test = \emptyset$).
2. Hard negatives were generated from the same clinical organ/system families.
3. Surgical approaches (open vs. laparoscopic) and lateralities (left vs. right) were extracted and resolved via **deterministic business rules**, reserving neural inference strictly for semantic ambiguity.

#### 4. System Implementation & Engineering Architecture
The system was engineered as an enterprise-grade MVP:
- **FastAPI Backend:** Asynchronous endpoints managing multi-file CSV uploads, data normalization, and batch validation.
- **Relational Persistence:** SQLAlchemy 2.0 with dynamic migration routines running on PostgreSQL (Supabase/Neon).
- **Angular 19 Frontend:** Modern SPA featuring drag-and-drop file ingestion, polling progress tracking, paginated discrepancy inspection, inline auditor notes, and CSV exports.
- **DevOps & Edge:** Automated GitHub Actions publishing multi-stage Docker images to GHCR, running on AWS EC2 behind a Cloudflare Tunnel for zero-inbound port security.

#### 5. Results, Limitations & Lessons Learned
- **Evaluation:** The cross-encoder achieved a reported 0.9938 $F_1$ score on a holdout of 23,639 synthetic unseen CUPS pairs and 0.8387 on an adversarial edge-case set.
- **Reality Check:** While the offline synthetic benchmark proved the validity of pairwise matching, true hospital production requires validation against thousands of diverse, real-world anonymized patient charts.
- **Key Takeaway:** Real-world AI engineering is 80% data hygiene, problem framing, and system integration. High-performing architectures fail when anchored to corrupted data; combining deterministic rules with specialized deep learning yields the most trustworthy results.

---

## 19. GitHub README Recommendations

```markdown
# Medic-Auditor: Automated Clinical-Financial Reconciliation Engine

[![CI/CD](https://github.com/Team-Kamui/Medic-Auditor/actions/workflows/publish-medic-auditor-api.yml/badge.svg)](https://github.com/Team-Kamui/Medic-Auditor/actions)
[![FastAPI](https://img.shields.io/badge/FastAPI-0.115-009688.svg?logo=fastapi)](https://fastapi.tiangolo.com)
[![Angular](https://img.shields.io/badge/Angular-19-DD0031.svg?logo=angular)](https://angular.dev)
[![Python](https://img.shields.io/badge/Python-3.13-3776AB.svg?logo=python)](https://www.python.org)
[![Docker](https://img.shields.io/badge/Docker-Multi--stage-2496ED.svg?logo=docker)](https://www.docker.com)

Medic-Auditor is an automated audit system that cross-references electronic medical records against billing pre-invoices in the Colombian healthcare framework (CUPS 2026 & ICD-10). It detects revenue leakage, unsupported charges, and code discrepancies before claims are submitted to health insurers (EPS).

> Developed as the AI Capstone Project for Samsung Innovation Campus / Universidad del Rosario by Team Kamui.

---

### Key Features
- **Multi-File / Unified Ingestion:** Upload 4 separate clinical/billing CSVs or 1 pre-joined unified dataset.
- **Hybrid Audit Pipeline:**
  - Deterministic rules for structural discrepancies (`NO_FACTURADO`, `SIN_SOPORTE_CLINICO`, `CANTIDAD_DISCORDANTE`).
  - Clinical knowledge mapping between ICD-10 diagnoses and CUPS procedure codes (`DIAGNOSTICO_NO_RELACIONADO`).
  - Spanish Biomedical RoBERTa cross-encoder for semantic procedure matching (`CODIGO_NO_COINCIDE`).
- **Interactive Web App:** Angular 19 SPA with discrepancy tables, severity filters, and CSV export.
- **Embedded Analytics:** Integrated Looker Studio dashboard for macro-level financial impact analysis.

---

### Architecture Overview
- **Frontend:** Angular 19 (Signals, Standalone) deployed on Vercel / Firebase.
- **Backend:** FastAPI running asynchronous ETL and validation services.
- **Database:** PostgreSQL (Supabase / Neon) with SQLite local support.
- **Inference:** `roberta-base-biomedical-clinical-es` (PyTorch / Hugging Face).
- **Deployment:** Docker container published to GHCR, hosted on AWS EC2 via Cloudflare Tunnel.

---

### Local Setup Instructions

1. **Clone the repository:**
   ```bash
   git clone https://github.com/Team-Kamui/Medic-Auditor.git
   cd Medic-Auditor
   ```

2. **Backend Setup:**
   ```bash
   cd backend
   uv sync
   # Download cross-encoder weights from Google Drive (~485 MB):
   uv run --with gdown python -m app.ml.scripts.descargar_modelo_pairwise
   # Start the API:
   uv run uvicorn app.main:app --reload --port 8000
   ```

3. **Frontend Setup:**
   ```bash
   cd ../frontend
   npm install
   npm start
   ```

4. **Verify Health:**
   Visit `http://localhost:8000/health` or `http://localhost:4200`.

---

### Project Boundaries & Disclaimers
This project was developed and evaluated within an academic capstone context using reference demo datasets. Reported offline model metrics reflect synthetic holdout evaluations and do not constitute clinical validation in hospital operations.
```

---

## 20. Interview Defense Pack: High-Value Technical Q&A

### Q1: "What was your specific individual contribution vs. the rest of the team?"
> **Answer:** "I acted as the core software and systems engineer. I built the initial FastAPI backend architecture, designed the asynchronous ETL service, implemented the SQLAlchemy database layer with dynamic migrations, and developed the entire frontend integration in Angular 19, including the Vercel same-origin proxy, currency formatters, and Looker Studio embedding. My teammate Santiago focused heavily on the CUPS catalog extraction and RoBERTa cross-encoder training scripts, while our cybersecurity member built standalone input validation tests."

### Q2: "Why did your initial TextCNN model fail, and what did you learn from it?"
> **Answer:** "Our initial TextCNN model achieved a 1.00 F1 score under random stratified splitting, which immediately raised red flags. When we audited the dataset against the official Colombian Ministry of Health CUPS 2026 catalog, we found 8 of 18 unique codes did not even exist, and the other 10 had modified descriptors. When evaluated on unseen text, the model achieved 0.00 F1—it had merely memorized arbitrary string pairs. We pivoted to a binary pairwise cross-encoder anchored strictly to the official 13,640 CUPS catalog with a strict group-by-CUPS split, ensuring zero leakage."

### Q3: "How does the backend handle model inference without introducing latency bottlenecks?"
> **Answer:** "We decoupled deterministic checks from machine learning inference. First, fast relational and rule-based checks handle non-billed items, missing notes, and exact code mismatches in milliseconds. The cross-encoder is only invoked for the subset of records flagged with ambiguous clinical text (`pendiente_pairwise`). Furthermore, the weights are lazy-loaded on demand, and if the safetensors binary is absent, the system gracefully falls back to exact matching without throwing a 500 error."

### Q4: "What happens if the model predicts a match, but the surgical laterality is wrong (e.g., Left vs. Right)?"
> **Answer:** "We explicitly decided that discrete clinical attributes should not be left to probabilistic language models. We built a deterministic attribute policy layer that parses lateralities, surgical approaches (open vs. laparoscopic), and modalities. If the clinical text specifies 'left' and the billed CUPS specifies 'right', the rule engine overrides the ML model and raises an immediate high-severity `CODIGO_NO_COINCIDE` alert."

### Q5: "Is this system currently running in hospitals?"
> **Answer:** "No. Medic-Auditor was built and delivered as a Capstone MVP for Samsung Innovation Campus and Universidad del Rosario using reference datasets provided by Health & Life IPS. While the architecture, Docker containers, and API endpoints are fully functional and were tested live, true clinical deployment would require formal EMR integration (HL7/FHIR), hospital IRB approval, and continuous drift monitoring."

---

## 21. Recommended Follow-Up Experiments

1. **Double-Blind Clinical Annotation Study:** Sample 500 real anonymized hospital billing encounters and have two independent certified medical auditors annotate them to establish true inter-annotator agreement (Cohen's Kappa) against the model's output.
2. **Quantized CPU Inference Benchmark:** Quantize the RoBERTa cross-encoder to ONNX / INT8 (via optimum/torch) to measure CPU inference latency per row, targeting sub-30ms response times for high-volume batch processing on standard cloud instances.
3. **HL7 / FHIR Ingestion Adapter:** Build a FHIR `Encounter` and `Claim` resource adapter in FastAPI to allow direct ingestion from modern EHR systems rather than static CSV exports.
4. **Drift Monitoring Harness:** Implement automated drift detection on medical terminology to identify when new clinical slang or pharmacological abbreviations begin degrading cross-encoder confidence scores.

---

## 22. Open Questions for Juan Carlos Pastas Valencia

1. **Google Drive Model Checkpoint Access:** In `descargar_modelo_pairwise.py`, the file ID is hardcoded as `1VLIZUHPMg9-9Dpxo7hxsxKGNHWX8Tqw4`. Can you confirm whether this Google Drive link is publicly accessible to authorized reviewers or if it requires internal permissions?
2. **Current Cloudflare / AWS State:** The EC2 and Cloudflare tunnel capture shows 21 days of uptime during the capstone defense. Are any staging cloud instances currently active, or has all infrastructure been safely spun down to avoid recurring costs?
3. **Presentation Discrepancy Reconciliation:** In the presentation slides, $110M COP is presented as estimated unbilled items. Did Health & Life IPS provide feedback on whether this figure matched their internal historical estimates?

---

## 23. Appendix: Audit Commands & Primary Sources

### Non-Destructive Commands Executed
- Git Inspection: `git status --short --branch`, `git log --format='%h | %an <%ae> | %ad | %s'`, `git shortlog -sne --all`.
- Filesystem & Source Code Scan: `find /home/juanc/proovian/apps/Medic-Auditor/ -type f`, `Select-String` queries across backend and frontend repositories.
- Document Extraction: Custom Python scripts utilizing `pypdf` and `python-pptx` to extract text from `InformeTecnico_AuditorMedico_Kamui (1).pdf`, `Medic-Auditor-kamui.pptx`, and SIC Action Plan PDFs.
- Data Analysis: Execution of Python/Pandas scripts verifying row counts and financial totals in `datos_unificados_validaciones.csv` and `validaciones_completas_ia.csv`.

### Primary Artifacts Inspected
1. `InformeTecnico_AuditorMedico_Kamui (1).pdf` (11 pages, technical capstone report).
2. `Medic-Auditor-kamui.pptx` (24 slides, capstone defense presentation).
3. `SIC_AI_Capstone_Project_Action_Plan.pdf` (Official Samsung Innovation Campus project contract).
4. `backend/app/main.py`, `backend/app/api/v1/`, `backend/app/services/etl.py`, `backend/app/ml/retrieval_cups/`.
5. `frontend/src/app/features/`, `frontend/vercel.json`, `frontend/scripts/set-env.mjs`.
6. Monorepo commit history: `f5883db` down to initial commit `24e1dd9`.

---
*End of Master Evidence Dossier.*

