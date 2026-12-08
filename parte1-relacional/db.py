import os
import psycopg2
from psycopg2.extras import RealDictCursor
from fastapi import HTTPException
from dotenv import load_dotenv, find_dotenv

load_dotenv(find_dotenv())


def get_connection():
    return psycopg2.connect(
        host=os.getenv("PG_HOST"),
        port=os.getenv("PG_PORT", "5432"),
        dbname=os.getenv("PG_DB"),
        user=os.getenv("PG_USER"),
        password=os.getenv("PG_PASSWORD")
    )


def executar_consulta(query: str, params=None, um_registro: bool = False):
    try:
        with get_connection() as conn:
            with conn.cursor(cursor_factory=RealDictCursor) as cur:
                cur.execute(query, params)
                return cur.fetchone() if um_registro else cur.fetchall()
    except psycopg2.Error as e:
        raise HTTPException(status_code=400, detail=str(e.pgerror or e))


def executar_comando(query: str, params=None, retornar: bool = False):
    conn = get_connection()
    try:
        with conn.cursor(cursor_factory=RealDictCursor) as cur:
            cur.execute(query, params)
            resultado = cur.fetchone() if retornar else cur.rowcount
        conn.commit()
        return resultado
    except psycopg2.errors.UniqueViolation as e:
        conn.rollback()
        raise HTTPException(status_code=409, detail=f"Registro duplicado: {e.pgerror}")
    except psycopg2.errors.ForeignKeyViolation as e:
        conn.rollback()
        raise HTTPException(status_code=400, detail=f"Violação de chave estrangeira: {e.pgerror}")
    except psycopg2.Error as e:
        conn.rollback()
        raise HTTPException(status_code=400, detail=str(e.pgerror or e))
    finally:
        conn.close()