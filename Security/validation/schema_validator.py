from __future__ import annotations

from dataclasses import dataclass

import pandas as pd


@dataclass(frozen=True)
class SchemaValidationResult:
    valid: bool
    errors: tuple[str, ...]


SCHEMAS_REQUERIDOS: dict[str, frozenset[str]] = {
    "pacientes": frozenset(
        {
            "id_paciente",
        }
    ),
    "atenciones": frozenset(
        {
            "id_atencion",
            "id_paciente",
        }
    ),
    "historia_clinica": frozenset(
        {
            "id_atencion",
            "id_paciente",
            "codigo_cups",
        }
    ),
    "prefactura": frozenset(
        {
            "id_atencion",
            "id_paciente",
            "codigo_cups_facturado",
        }
    ),
}


class SchemaValidator:

    def validate(
        self,
        dataset_name: str,
        df: pd.DataFrame,
    ) -> SchemaValidationResult:

        errors: list[str] = []

        required_columns = SCHEMAS_REQUERIDOS.get(dataset_name)

        if required_columns is None:
            return SchemaValidationResult(
                valid=False,
                errors=(
                    f"Dataset no reconocido: {dataset_name}",
                ),
            )

        actual_columns = {
            str(column).strip()
            for column in df.columns
        }

        missing_columns = sorted(
            required_columns - actual_columns
        )

        if missing_columns:
            errors.append(
                "Faltan columnas obligatorias: "
                + ", ".join(missing_columns)
            )

        for column in sorted(required_columns & actual_columns):
            valores = df[column]

            vacios = (
                valores.isna()
                | valores.astype(str).str.strip().eq("")
            )

            if vacios.any():
                cantidad = int(vacios.sum())

                errors.append(
                    f"La columna '{column}' contiene "
                    f"{cantidad} valor(es) vacío(s)."
                )

        return SchemaValidationResult(
            valid=not errors,
            errors=tuple(errors),
        )


schema_validator = SchemaValidator()
