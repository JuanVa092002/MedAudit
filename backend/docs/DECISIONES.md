# Decisiones de diseño

Registro de decisiones para que el equipo no tenga que adivinar el *por qué*.

## Producto

| Decisión | Motivo |
|----------|--------|
| Usuario final no técnico (cajera IPS) | Sube CSV con botón; no hace ETL manual |
| API expone dataset completo sin recortar campos | Frontend, BI y ML eligen qué usar; evita cuellos de botella entre equipos |
| Vista API por línea, UI puede agrupar por atención | El CSV unificado es por detalle; el mockup es por `id_atencion` |
| MVP sin autenticación | Acelerar integración; JWT en fase 2 |

## Datos

| Decisión | Motivo |
|----------|--------|
| `datos_unificados_validaciones.csv` como única fuente de verdad | Dataset ya procesado y validado por el equipo de datos |
| `data_entregada_IPS/` solo como referencia de estructura | No mezclar crudos con el dataset oficial del sistema |
| Seed automático al arrancar si BD vacía | Demo y desarrollo sin pasos extra |
| Flags en CSV (0/1) + objeto `flags` en JSON | Compatibilidad con BI/Excel y comodidad para la UI |

## Backend

| Decisión | Motivo |
|----------|--------|
| FastAPI + Pydantic v2 | OpenAPI automático (Swagger), tipado fuerte, rápido de iterar |
| SQLite en MVP | Cero configuración local; suficiente para capstone y demo |
| SQLAlchemy ORM | Migración futura a Postgres sin reescribir lógica |
| `services/` separado de `api/` | Testear negocio sin HTTP; endpoints delgados |
| ETL en background (`BackgroundTasks`) | Upload responde rápido; procesamiento no bloquea |
| Código en español (funciones, clases, docstrings) | Equipo hispanohablante; lectura rápida del código |
| Rutas API en español donde aplica (`/validaciones`, `/cargas`) | Consistencia con dominio del negocio |
| Nombres de campos JSON alineados al CSV (`CANTIDAD_DISCORDANTE`, `id_atencion`) | Paridad con dataset y herramientas BI |

## ML/DL

| Decisión | Motivo |
|----------|--------|
| Patrón puerto (`PuertoModeloAuditor`) + adapters | MLE/DLE reemplazan dummy sin tocar rutas HTTP |
| Modelos dummy en MVP | Desbloquear Frontend y flujo de auditoría antes del modelo real |
| Inferencia por `id_validacion`, `id_detalle` o `id_atencion` | Flexibilidad según pantalla (línea vs atención completa) |
| Guardar predicciones en tabla `predicciones` | Trazabilidad y métricas futuras |

## Documentación

| Decisión | Motivo |
|----------|--------|
| README raíz + `backend/docs/` + README por módulo | Onboarding en capas: proyecto → arquitectura → código |
| Swagger como contrato vivo de la API | No duplicar endpoints a mano; siempre actualizado |
| Smoke tests (`pytest`) | Verificar que la API arranca y responde en CI/local |

## Pendiente de decidir (fase 2)

| Tema | Opciones |
|------|----------|
| Base de datos producción | Postgres en Render, Supabase, Neon |
| Auth | JWT, API keys por IPS, OAuth |
| Deploy | Render web service, Vercel (solo frontend), Docker |
| Modelo ML vs DL en producción | Uno, ambos, o ensemble |

Seguimiento → [ROADMAP.md](ROADMAP.md).
