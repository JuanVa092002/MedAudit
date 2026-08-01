from __future__ import annotations

from dataclasses import dataclass
from io import BytesIO

import pandas as pd

from Security.config.security_config import security_config


@dataclass(frozen=True)
class DatasetValidationResult:
    valid: bool
    errors: tuple[str, ...]
    rows: int = 0
    columns: int = 0


class DatasetValidator:

    def validate(
        self,
        filename: str | None,
        content: bytes,
        required_columns: set[str] | frozenset[str] | None = None,
    ) -> DatasetValidationResult:

        errors: list[str] = []

        if not content:
            return DatasetValidationResult(
                valid=False,
                errors=("El dataset está vacío.",),
            )

        extension = self._get_extension(filename)

        if extension not in {"csv", "xlsx"}:
            return DatasetValidationResult(
                valid=False,
                errors=("El formato del dataset no está permitido.",),
            )

        try:
            if extension == "csv":
                df = pd.read_csv(BytesIO(content))
            else:
                df = pd.read_excel(BytesIO(content))
        except UnicodeDecodeError:
            return DatasetValidationResult(
                valid=False,
                errors=("El CSV no utiliza una codificación válida.",),
            )
        except (pd.errors.ParserError, ValueError, TypeError) as exc:
            return DatasetValidationResult(
                valid=False,
                errors=(f"No se pudo interpretar el dataset: {exc}",),
            )
        except Exception:
            return DatasetValidationResult(
                valid=False,
                errors=("No se pudo interpretar el dataset.",),
            )

        rows, columns = df.shape

        if rows > security_config.MAX_ROWS:
            errors.append(
                f"El dataset supera el máximo de "
                f"{security_config.MAX_ROWS:,} filas."
            )

        if columns > security_config.MAX_COLUMNS:
            errors.append(
                f"El dataset supera el máximo de "
                f"{security_config.MAX_COLUMNS} columnas."
            )

        if required_columns:
            actual = {str(column).strip() for column in df.columns}
            missing = sorted(required_columns - actual)

            if missing:
                errors.append(
                    "Faltan columnas obligatorias: "
                    + ", ".join(missing)
                )

        return DatasetValidationResult(
            valid=not errors,
            errors=tuple(errors),
            rows=rows,
            columns=columns,
        )

    @staticmethod
    def _get_extension(filename: str | None) -> str | None:
        if not filename:
            return None

        if "." not in filename:
            return None

        return filename.rsplit(".", 1)[1].lower()


dataset_validator = DatasetValidator()
