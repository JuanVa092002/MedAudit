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
| Patrón puerto (`PuertoModeloDl`) + adapters | DLE reemplaza el dummy sin tocar rutas HTTP |
| Adapter dummy ML en MVP | Desbloquear Frontend y flujo de auditoría antes del modelo real |
| Capa de conocimiento CIE-10/CUPS determinística (`knowledge.py`) | Decisiones audtables sin DL; el coseno RoBERTa queda solo como evidencia informativa |
| Codificación CUPS automática (TextCNN + BETO) | Tarea DL del capstone; compara CNN con transfer learning vs transformer fine-tuned |
| Inferencia por `id_validacion`, `id_detalle` o `id_atencion` | Flexibilidad según pantalla (línea vs atención completa) |
| Sin tabla `predicciones` en el MVP | La UI no consulta historial de inferencia; el valor IA va en el export |

## Export con IA (multi-label)

| Decisión | Motivo |
|----------|--------|
| Enriquecimiento IA **siempre activo** en `/export` (sin parámetro `incluir_ia`) | El dataset exportado es uno solo: validado + etiquetado con IA para BI y ML |
| `CODIGO_NO_COINCIDE` con verificación DL (TextCNN predict-and-compare) además de la regla exacta | La regla exacta nunca dispara (HC y prefactura traen el mismo código); el modelo re-deriva el código esperado del texto clínico |
| 5 columnas binarias (0/1) en `CONSTANT_CASE` | Modelo multi-label en lugar de una sola clase; un caso puede tener varias inconsistencias activas |
| `alertas` (etiquetas activas separadas por ` \| `) en lugar de `alerta_principal`/`inconsistencia`/`descripcion_inconsistencia` | Listar todas las activas, no solo una; menos columnas redundantes |
| `severidad` = la más crítica activa, o **vacía** si ninguna | Diferenciar visualmente "sin inconsistencia" de "consistente con baja severidad" |
| `VALIDADO` se reCalcula a 0 si cualquiera de las 5 binarias está activa | Evitar contradicción (un caso con inconsistencia no puede estar validado) |
| `justificacion` sin `ACCION:` inline (la acción va en `accion_recomendada`) | Separar descripción de acción; evitar duplicación de texto entre columnas |
| Justificación de `DIAGNOSTICO_NO_RELACIONADO` sin afirmar clínica absoluta | La KB no pudo mapear los códigos; se menciona la discrepancia y se pide revisión humana, sin decir "no justifica clínicamente" |
| Enriquecimiento sin cargar el RoBERTa | El export es masivo; la capa de conocimiento determinística decide y el compositor arma el texto, sin inferencia cara |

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
