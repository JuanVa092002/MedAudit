# Operar MedAudit con varias clínicas

## Cómo están separados los datos

Cada clínica tiene **su propia base de datos** (`medaudit_<identificador>`) en el
mismo servidor Postgres. La base principal guarda las cuentas, el registro de
actividad y la clínica de demostración. Nadie ve datos sin iniciar sesión, y una
sesión solo abre la base de su clínica.

Los archivos subidos se borran al terminar de procesarlos. Una auditoría se puede
borrar por la API (`DELETE /api/v1/cargas/{id}`, solo administradores).

## Dar de alta una clínica

Los comandos se corren en el servidor. Las claves se piden por teclado.

```bash
docker exec -it -u app medic-auditor-api .venv/bin/python -m app.admin crear-clinica norte "Clínica del Norte"
```

```bash
docker exec -it -u app medic-auditor-api .venv/bin/python -m app.admin crear-usuario norte ana@norte.co "Ana Ruiz" --rol admin
```

| Comando | Para qué |
|---|---|
| `listar` | Clínicas y usuarios |
| `restablecer-clave <correo>` | Clave nueva; cierra sus sesiones |
| `desactivar-usuario <correo>` | Quitar el acceso |
| `actividad <clínica>` | Últimos 100 ingresos, cargas, descargas y borrados |
| `ajustes <clínica> <archivo.json>` | Columnas y vocabulario propios |
| `borrar-clinica <clínica> --confirmo <clínica>` | Elimina sus datos por completo |

## Adaptar los archivos de una clínica

Se aceptan CSV (coma, punto y coma, tabulador o barra; UTF-8 o Windows) y Excel
`.xlsx`. No importan tildes, mayúsculas ni espacios en los títulos. Los montos
pueden venir como `$ 1.234.567,50` o `1234567.5`; el sexo como M/F,
Masculino/Femenino o H/M.

Columnas que hacen falta:

| Archivo | Obligatorias |
|---|---|
| pacientes | `id_paciente`, `sexo` |
| atenciones | `id_atencion`, `id_paciente`, `diagnostico_principal_cie10`, `descripcion_diagnostico` |
| historia_clinica | `id_atencion`, `codigo_cups`, `descripcion`, `cantidad_realizada`, `soporte_clinico` |
| prefactura | `id_atencion`, `codigo_cups_facturado`, `descripcion_servicio_facturado`, `cantidad_facturada`, `valor_unitario` |

Si la clínica usa otros nombres, se traducen una sola vez:

```json
{
  "columnas": { "historia_clinica": { "id_atencion": "NUM_ADMISION" } },
  "valores": { "sexo": { "1": "M", "2": "F" } },
  "equivalencias": { "902210": ["cuadro hemático"] }
}
```

`equivalencias` son las palabras con las que la clínica nombra un código CUPS;
evitan que el modelo las marque como error.

Un archivo con un valor que no se entiende se rechaza indicando columna y fila.

## Antes de cobrarle a una clínica

El modelo semántico no está medido con el vocabulario de cada clínica nueva. En
el piloto, su auditor debe revisar una muestra de hallazgos de «Código no
coincide» y con ella completar `equivalencias`.

## Desplegar

1. Copia de seguridad: `./backend/scripts/respaldar.sh` (la primera vez descarga la imagen `postgres:17-alpine`)
2. Guardar la imagen actual: `docker tag medic-auditor-api:prod-local medic-auditor-api:prod-prev`
3. `docker compose -f backend/compose.pc.yml up -d --build`
   (al arrancar crea las tablas de cuentas y pone al día las existentes)
4. Crear tu usuario de la demostración (sin él no se puede entrar):
   `docker exec -it -u app medic-auditor-api .venv/bin/python -m app.admin crear-usuario demo <correo> "<nombre>" --rol admin`
5. Solo si cambiaron las reglas de cruce, rehacer la demostración:
   `docker exec -it -u app medic-auditor-api .venv/bin/python -m app.admin resembrar-demo --confirmo demo`
6. Construir y publicar el frontend.

**Volver atrás:** `docker tag medic-auditor-api:prod-prev medic-auditor-api:prod-local`
y `docker compose -f backend/compose.pc.yml up -d`.

## Capacidad medida

93.480 líneas (36.000 atenciones) en un equipo de 20 núcleos: resultados a los
22 s, revisión con modelo completa a los 34 s, pico de 1,4 GB de memoria. Las
cargas grandes se procesan de una en una. La API corre en **un solo proceso**.

## Lo que todavía depende de cómo se aloje

- Un servidor que no sea un computador personal, con copias programadas.
- La sección Analytics es un informe de Looker Studio sobre la demostración; las
  demás clínicas no la ven.
- No hay recuperación de clave por correo ni segundo factor.
