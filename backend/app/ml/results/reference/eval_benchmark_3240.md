# Evaluacion DL — 2026-08-03T23:57:30.731037+00:00

- Caso: Auditor medico digital: cruzar Historia Clinica vs prefactura y emitir alertas preventivas antes del cobro (fugas, glosas, cantidad).
- Tarea: `deteccion_binaria_alerta_preventiva (NO_FACTURADO | SIN_SOPORTE_CLINICO | CANTIDAD_DISCORDANTE | VALIDADO=0)`
- Dataset: `others/data/datos_unificados_validaciones.csv`
- Pipeline: `reglas_estructurales + similitud_semantica_DL`
- Muestras: **3240** (positivos=520, prevalencia=0.1605)
- Ranking por: **f1**
- Ganador: **roberta-biomedical**

## Comparacion

| rank | modelo | accuracy | precision | recall | f1 | f1_macro | roc_auc | pr_auc | mcc | balanced_acc | especificidad | fnr | fpr | npv |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| 1 | roberta-biomedical | 1.0000 | 1.0000 | 1.0000 | 1.0000 | 1.0000 | 1.0000 | 1.0000 | 1.0000 | 1.0000 | 1.0000 | 0.0000 | 0.0000 | 1.0000 |
| 2 | distilbert-multilingual | 1.0000 | 1.0000 | 1.0000 | 1.0000 | 1.0000 | 1.0000 | 1.0000 | 1.0000 | 1.0000 | 1.0000 | 0.0000 | 0.0000 | 1.0000 |
| 3 | beto | 0.9861 | 0.9204 | 1.0000 | 0.9585 | 0.9751 | 1.0000 | 1.0000 | 0.9514 | 0.9917 | 0.9835 | 0.0000 | 0.0165 | 1.0000 |
| 4 | bert-espanol | 0.5926 | 0.2826 | 1.0000 | 0.4407 | 0.5601 | 1.0000 | 1.0000 | 0.3814 | 0.7574 | 0.5147 | 0.0000 | 0.4853 | 1.0000 |

## Notas de interpretacion (auditor medico)

- Dataset desbalanceado (~16% positivos): prioriza **Recall**, **F1**, **PR-AUC** y **FNR** sobre accuracy cruda.
- **Recall / FNR**: fugas no detectadas (NO_FACTURADO perdido) cuestan ingreso.
- **Precision / FPR**: falsas alertas aumentan carga operativa de revision.
- **ROC-AUC / PR-AUC**: usan `score_inconsistencia` continuo (ranking de riesgo).
- Clasificacion dura mezcla **reglas estructurales** + capa semantica DL; si las reglas ya cubren el label, los 4 modelos pueden empatar en F1 y diferenciarse en AUC / latencia / alertas semanticas extra.
