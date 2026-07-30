"""Smoke test: endpoints que consume el frontend Angular vía proxy ng serve."""

from __future__ import annotations

import json
import sys
import time
from pathlib import Path
from urllib.error import HTTPError, URLError
from urllib.request import Request, urlopen

BASE = "http://localhost:4200"
API = f"{BASE}/api/v1"
RAIZ = Path(__file__).resolve().parents[2]
SEP = RAIZ / "others" / "data" / "prueba_pequena" / "separados"
UNI = RAIZ / "others" / "data" / "prueba_pequena" / "datos_prueba_unificado_30.csv"

results: list[tuple[str, str, int | str, str]] = []


def req(
    method: str,
    url: str,
    data: bytes | None = None,
    headers: dict | None = None,
    timeout: int = 60,
):
    h = {
        "Accept": "application/json",
        # Cloudflare (túnel) bloquea el UA por defecto de urllib (Error 1010).
        "User-Agent": (
            "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
            "AppleWebKit/537.36 (KHTML, like Gecko) "
            "Chrome/120.0.0.0 Safari/537.36"
        ),
        **(headers or {}),
    }
    request = Request(url, data=data, headers=h, method=method)
    try:
        with urlopen(request, timeout=timeout) as resp:
            return resp.status, resp.read(), dict(resp.headers)
    except HTTPError as e:
        body = e.read() if e.fp else b""
        return e.code, body, dict(e.headers or {})
    except URLError as e:
        return 0, str(e.reason).encode(), {}


def check(
    name: str,
    method: str,
    url: str,
    *,
    ok: set[int] | None = None,
    data: bytes | None = None,
    headers: dict | None = None,
    timeout: int = 60,
    quiet: bool = False,
):
    ok_codes = ok or {200}
    status, body, _ = req(method, url, data=data, headers=headers, timeout=timeout)
    passed = status in ok_codes
    try:
        snippet = json.dumps(json.loads(body.decode("utf-8", errors="replace")), ensure_ascii=False)[
            :140
        ]
    except Exception:
        snippet = body[:100].decode("utf-8", errors="replace")
    mark = "PASS" if passed else "FAIL"
    results.append((mark, name, status, snippet))
    if not quiet:
        print(f"[{mark}] {name} → {status} {snippet}")
    return status, (body if passed else None)


def multipart(fields: list[tuple[str, str, bytes]]) -> tuple[bytes, str]:
    boundary = "----SmokeBoundary7MA4YWxkTrZu0gW"
    parts: list[bytes] = []
    for name, filename, content in fields:
        parts.append(
            (
                f"--{boundary}\r\n"
                f'Content-Disposition: form-data; name="{name}"; filename="{filename}"\r\n'
                f"Content-Type: text/csv\r\n\r\n"
            ).encode()
            + content
            + b"\r\n"
        )
    body = b"".join(parts) + f"--{boundary}--\r\n".encode()
    return body, boundary


def poll_carga(carga_id: str, label: str) -> str | None:
    final = None
    for _ in range(45):
        status, body, _ = req("GET", f"{API}/cargas/{carga_id}")
        if status == 200:
            estado = json.loads(body)["estado"]
            if estado in {"lista", "error"}:
                final = estado
                break
        time.sleep(1)
    mark = "PASS" if final == "lista" else "FAIL"
    results.append((mark, label, final or "timeout", ""))
    print(f"[{mark}] {label} → {final}")
    if final == "error":
        check(f"GET errores {carga_id}", "GET", f"{API}/cargas/{carga_id}/errores", ok={200, 404})
    return final


def main() -> int:
    print("=== Comunicacion Frontend proxy -> Backend remoto ===")
    print(f"Base: {BASE}\n")

    # Home
    check("GET /health", "GET", f"{BASE}/health")
    check("GET /api/v1/health", "GET", f"{API}/health")
    check("GET /api/v1/meta", "GET", f"{API}/meta")
    check("GET /api/v1/inferencia/status", "GET", f"{API}/inferencia/status")
    check("GET /api/v1/modelos", "GET", f"{API}/modelos")

    # Cargas
    _, body = check("GET /api/v1/cargas", "GET", f"{API}/cargas")
    carga_id = None
    if body:
        items = json.loads(body).get("items") or []
        if items:
            carga_id = items[0]["carga_id"]
            check("GET /api/v1/cargas/{id}", "GET", f"{API}/cargas/{carga_id}")

    # Validaciones / analytics / result
    check("GET /api/v1/validaciones/resumen", "GET", f"{API}/validaciones/resumen")
    if carga_id:
        check(
            "GET /api/v1/validaciones/resumen?carga_id",
            "GET",
            f"{API}/validaciones/resumen?carga_id={carga_id}",
        )

    _, body = check(
        "GET /api/v1/validaciones (page)",
        "GET",
        f"{API}/validaciones?page=1&page_size=5",
    )
    validacion_id = None
    if body:
        items = json.loads(body).get("items") or []
        if items:
            validacion_id = items[0]["id"]
            check(
                "GET /api/v1/validaciones/{id}",
                "GET",
                f"{API}/validaciones/{validacion_id}",
            )

    check("GET /api/v1/validaciones/schema", "GET", f"{API}/validaciones/schema")
    check(
        "GET /api/v1/validaciones/export?format=csv",
        "GET",
        f"{API}/validaciones/export?format=csv",
        timeout=180,
    )

    # Acciones de resultado
    if validacion_id:
        check(
            "POST /api/v1/validaciones/{id}/auditar",
            "POST",
            f"{API}/validaciones/{validacion_id}/auditar",
            data=b"{}",
            headers={"Content-Type": "application/json"},
            timeout=180,
        )
        check(
            "POST /api/v1/validaciones/{id}/revalidar",
            "POST",
            f"{API}/validaciones/{validacion_id}/revalidar",
            data=b"{}",
            headers={"Content-Type": "application/json"},
        )
        patch = json.dumps({"nota_auditor": "smoke-test-frontend"}).encode()
        check(
            "PATCH /api/v1/validaciones/{id}",
            "PATCH",
            f"{API}/validaciones/{validacion_id}",
            data=patch,
            headers={"Content-Type": "application/json"},
        )
        payload = json.dumps({"id_validacion": validacion_id}).encode()
        check(
            "POST /api/v1/inferencia",
            "POST",
            f"{API}/inferencia",
            data=payload,
            headers={"Content-Type": "application/json"},
            timeout=180,
            ok={200, 404, 503},
        )

    # Codificación (503 válido si no hay artefactos)
    payload = json.dumps(
        {"descripcion": "Consulta de medicina general", "modelo": "bert"}
    ).encode()
    check(
        "POST /api/v1/codificacion/predecir",
        "POST",
        f"{API}/codificacion/predecir",
        data=payload,
        headers={"Content-Type": "application/json"},
        ok={200, 503},
        timeout=120,
    )

    # Upload unificado
    if UNI.exists():
        body, boundary = multipart(
            [("file", "datos_prueba_unificado_30.csv", UNI.read_bytes())]
        )
        _, resp = check(
            "POST /api/v1/cargas/unificado",
            "POST",
            f"{API}/cargas/unificado",
            data=body,
            headers={"Content-Type": f"multipart/form-data; boundary={boundary}"},
            ok={202},
            timeout=120,
        )
        if resp:
            new_carga = json.loads(resp)["carga_id"]
            final = poll_carga(new_carga, f"ETL unificado {new_carga}")
            if final == "lista":
                check(
                    "GET resumen post-carga unificada",
                    "GET",
                    f"{API}/validaciones/resumen?carga_id={new_carga}",
                )
                check(
                    "GET validaciones post-carga unificada",
                    "GET",
                    f"{API}/validaciones?carga_id={new_carga}&page=1&page_size=5",
                )

    # Upload 4 CSV
    needed = ["pacientes.csv", "atenciones.csv", "historia_clinica.csv", "prefactura.csv"]
    if all((SEP / f).exists() for f in needed):
        fields = [
            ("pacientes", "pacientes.csv", (SEP / "pacientes.csv").read_bytes()),
            ("atenciones", "atenciones.csv", (SEP / "atenciones.csv").read_bytes()),
            (
                "historia_clinica",
                "historia_clinica.csv",
                (SEP / "historia_clinica.csv").read_bytes(),
            ),
            ("prefactura", "prefactura.csv", (SEP / "prefactura.csv").read_bytes()),
        ]
        body, boundary = multipart(fields)
        _, resp = check(
            "POST /api/v1/cargas (4 CSV)",
            "POST",
            f"{API}/cargas",
            data=body,
            headers={"Content-Type": f"multipart/form-data; boundary={boundary}"},
            ok={202},
            timeout=120,
        )
        if resp:
            cid = json.loads(resp)["carga_id"]
            final = poll_carga(cid, f"ETL 4 CSV {cid}")
            if final == "lista":
                check(
                    "GET resumen post-carga 4 CSV",
                    "GET",
                    f"{API}/validaciones/resumen?carga_id={cid}",
                )

    print("\n=== RESUMEN ===")
    passed = sum(1 for r in results if r[0] == "PASS")
    failed = sum(1 for r in results if r[0] == "FAIL")
    print(f"PASS={passed} FAIL={failed} TOTAL={len(results)}")
    if failed:
        print("\nFallidos:")
        for mark, name, status, snippet in results:
            if mark == "FAIL":
                print(f"  - {name}: {status} {snippet}")
        return 1
    print("Comunicación frontend↔backend OK.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
