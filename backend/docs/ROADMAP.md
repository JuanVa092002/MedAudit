# Roadmap

Estado del capstone y trabajo pendiente. Actualizar al cerrar cada sprint o daily.

## Hecho (backend MVP)

- [x] API FastAPI con CORS y health/meta
- [x] Seed desde `others/data/datos_unificados_validaciones.csv`
- [x] CRUD y consultas de validaciones (paginación, filtros, resumen)
- [x] Export CSV/JSON para BI y ML
- [x] Upload IPS + ETL en background
- [x] Reglas de banderas (`NO_FACTURADO`, `CANTIDAD_DISCORDANTE`, etc.)
- [x] Inferencia ML/DL con adapters dummy
- [x] Swagger automático en `/docs`
- [x] Smoke tests (`uv run pytest`)
- [x] Documentación en español (código + READMEs)
- [x] Docs en `backend/docs/` + README raíz del proyecto

## En progreso / por equipo

| Área | Responsable | Estado |
|------|-------------|--------|
| Frontend (dashboard, upload, detalle) | Frontend | ⏳ Repo sin carpeta `frontend/` aún |
| Modelo ML tabular | ML Engineer | ⏳ Reemplazar `dummy_ml.py` |
| Modelo DL | DL Engineer | ✅ Adapters RoBERTa/BETO/DistilBERT + capstone TextCNN/BETO; ⏳ modelo real final |
| Pipelines de datos | Data Engineer | ⏳ Mejorar ETL si IPS entrega formatos distintos |
| Dashboards BI | Data / BI | ⏳ Conectar a export API |
| Seguridad (auth, inventario) | Cybersecurity | ⏳ MVP sin JWT |

## Próximos pasos sugeridos

### Corto plazo

1. **Frontend**: consumir `GET /validaciones/resumen` y tabla paginada.
2. **Frontend**: pantalla de upload con `POST /cargas` y polling de estado.
3. **ML**: entrenar con `GET /validaciones/export?format=csv`.
4. **ML**: implementar `predecir()` real en `app/ml/adapters/`.

### Mediano plazo

5. Autenticación (JWT o API key por IPS).
6. Postgres en lugar de SQLite para producción.
7. Deploy backend en Render (ver reglas de `0.0.0.0:$PORT`).
8. Endpoint agregado por atención (`GET /atenciones`) si el frontend lo necesita.

### Largo plazo

9. Modelo en producción con versionado (`GET /modelos`).
10. Auditoría de cambios (quién corrigió qué en `PATCH /validaciones`).
11. Notificaciones a la IPS por inconsistencias críticas.

## Criterios de “listo para demo”

- [ ] Backend desplegado con URL pública
- [ ] Frontend conectado a la API
- [ ] Al menos un modelo no-dummy en inferencia
- [ ] Un dashboard BI o pantalla de KPIs funcional
- [ ] Flujo completo: subir CSV → ver alertas → corregir → revalidar
