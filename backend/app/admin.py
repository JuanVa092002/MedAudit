"""Alta y mantenimiento de clínicas y usuarios desde el servidor.

    python -m app.admin crear-clinica norte "Clínica del Norte"
    python -m app.admin crear-usuario norte ana@norte.co "Ana Ruiz" --rol admin
    python -m app.admin ajustes norte ajustes.json
    python -m app.admin listar
    python -m app.admin resembrar-demo --confirmo demo

Las claves se piden por teclado (o por la variable ``MEDAUDIT_CLAVE``): nunca
como argumento, para que no queden en el historial.
"""

from __future__ import annotations

import argparse
import getpass
import json
import os
import sys
from pathlib import Path

from sqlalchemy import select

from app.config import settings
from app.core import database
from app.models.control import Actividad, Organizacion
from app.services import cuentas
from app.services.seed import resembrar_demo


def _pedir_clave() -> str:
    if clave := os.environ.get("MEDAUDIT_CLAVE"):
        return clave
    clave = getpass.getpass(f"Clave (mínimo {cuentas.LARGO_MINIMO_CLAVE} caracteres): ")
    if getpass.getpass("Repite la clave: ") != clave:
        raise cuentas.ErrorCuentas("Las claves no coinciden.")
    return clave


def _argumentos() -> argparse.Namespace:
    p = argparse.ArgumentParser(prog="python -m app.admin", description="Administración")
    sub = p.add_subparsers(dest="orden", required=True)
    for orden, argumentos in {
        "crear-clinica": ("slug", "nombre"),
        "crear-usuario": ("slug", "correo", "nombre"),
        "restablecer-clave": ("correo",),
        "desactivar-usuario": ("correo",),
        "ajustes": ("slug", "archivo"),
        "actividad": ("slug",),
        "borrar-clinica": ("slug",),
        "resembrar-demo": (),
        "listar": (),
    }.items():
        s = sub.add_parser(orden)
        for argumento in argumentos:
            s.add_argument(argumento)
        if orden == "crear-usuario":
            s.add_argument("--rol", choices=cuentas.ROLES, default="auditor")
        if orden in ("borrar-clinica", "resembrar-demo"):
            s.add_argument("--confirmo", help="Repite el identificador para confirmar")
    return p.parse_args()


def _ejecutar(args: argparse.Namespace, db) -> None:
    if args.orden == "crear-clinica":
        org = cuentas.crear_organizacion(db, args.slug, args.nombre)
        print(f"Clínica «{org.nombre}» creada con su base {org.base_datos}.")
    elif args.orden == "crear-usuario":
        usuario = cuentas.crear_usuario(
            db, args.slug, args.correo, args.nombre, _pedir_clave(), args.rol
        )
        print(f"Usuario {usuario.correo} creado.")
    elif args.orden == "restablecer-clave":
        cuentas.restablecer_clave(db, args.correo, _pedir_clave())
        print("Clave cambiada y sesiones cerradas.")
    elif args.orden == "desactivar-usuario":
        cuentas.desactivar_usuario(db, args.correo)
        print("Usuario desactivado.")
    elif args.orden == "ajustes":
        cuentas.guardar_ajustes(db, args.slug, json.loads(Path(args.archivo).read_text("utf-8")))
        print("Ajustes guardados.")
    elif args.orden == "actividad":
        org = cuentas.organizacion_por_slug(db, args.slug)
        if not org:
            raise cuentas.ErrorCuentas(f"No existe la clínica «{args.slug}».")
        consulta = (
            select(Actividad)
            .where(Actividad.organizacion_id == org.id)
            .order_by(Actividad.id.desc())
            .limit(100)
        )
        for a in db.scalars(consulta):
            quien, que = a.usuario or "-", a.detalle or ""
            print(f"{a.cuando:%Y-%m-%d %H:%M}  {quien:30}  {a.accion:20}  {que}")
    elif args.orden == "resembrar-demo":
        if args.confirmo != cuentas.SLUG_DEMO:
            raise cuentas.ErrorCuentas(
                "Se rehará la carga «seed-inicial» de la demostración. Añade --confirmo demo"
            )
        total = resembrar_demo(db, settings.seed_csv_path)
        print(f"Demostración rehecha con {total} registros.")
    elif args.orden == "borrar-clinica":
        if args.confirmo != args.slug:
            raise cuentas.ErrorCuentas(
                f"Se borrarán TODOS los datos de «{args.slug}». Añade --confirmo {args.slug}"
            )
        cuentas.borrar_organizacion(db, args.slug)
        print("Clínica borrada.")
    else:
        for org in db.scalars(select(Organizacion).order_by(Organizacion.slug)):
            print(f"{org.slug:16} {org.nombre}  ({org.base_datos or 'base principal'})")
            for u in cuentas.usuarios_de(db, org.id):
                print(f"    {u.correo:36} {u.rol:8} {'' if u.activo else 'DESACTIVADO'}")


def main() -> int:
    args = _argumentos()
    database.inicializar_control()
    database.inicializar_bd()
    db = database.SesionLocal()
    try:
        cuentas.asegurar_demo(db)
        _ejecutar(args, db)
    except (cuentas.ErrorCuentas, OSError, json.JSONDecodeError) as exc:
        print(f"Error: {exc}", file=sys.stderr)
        return 1
    finally:
        db.close()
    return 0


if __name__ == "__main__":
    sys.exit(main())
