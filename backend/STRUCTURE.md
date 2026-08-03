# Mapa del backend

```text
backend/
├── app/
│   ├── main.py            Arranque FastAPI + CORS + seed
│   ├── api/v1/            Endpoints (cargas, validaciones, health)
│   ├── schemas/           Contratos Pydantic
│   ├── models/            Tablas SQLAlchemy
│   ├── services/          ETL, reglas, consultas, enriquecimiento
│   ├── ml/                Knowledge CIE-10/CUPS, pairwise CUPS, adapters
│   └── core/              BD
├── docs/                  Arquitectura, datos, deploy
├── scripts/               setup, e2e
├── storage/               Runtime (gitignored): BD local, uploads
└── tests/
```

| Si necesitas… | Mira |
|---------------|------|
| Contratos HTTP | `app/api/v1/` + `app/schemas/` + `/docs` |
| ETL IPS → unificado | `app/services/etl.py` |
| Flags estructurales | `app/services/rules.py` |
| IA del export | `app/ml/` + `app/services/enriquecimiento.py` |
