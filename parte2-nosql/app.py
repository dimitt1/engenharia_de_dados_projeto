from datetime import date, datetime
from typing import Optional

from fastapi import FastAPI, HTTPException, status
from pymongo.errors import DuplicateKeyError, WriteError

from db import get_db
from schemas import (
    CursoCreate,
    CursoUpdate,
    EstudanteCreate,
    EstudanteUpdate,
    UsuarioCreate,
    UsuarioUpdate,
    VinculoCreate,
    VinculoUpdate,
)

_, db = get_db()

app = FastAPI(
    title="CRUD NoSQL - Universidade (Parte 2)",
    description="API REST para manipulação de Usuários, Estudantes, Vínculos (embutidos) e Cursos no MongoDB na AWS.",
    version="1.0.0",
)


def to_bson_date(valor: Optional[date]) -> Optional[datetime]:
    # O PyMongo espera datetime para gravar como BSON Date
    if valor is None:
        return None
    return datetime(valor.year, valor.month, valor.day)


def serialize_doc(doc: dict) -> dict:
    if not doc:
        return doc
    out = {k: v for k, v in doc.items() if k != "_id"}
    for k, v in out.items():
        if isinstance(v, datetime):
            out[k] = v.date().isoformat()
        elif isinstance(v, list):
            out[k] = [serialize_doc(item) if isinstance(item, dict) else item for item in v]
    return out


def next_id_curso() -> int:
    ultimo = db.cursos.find_one(sort=[("id_curso", -1)])
    return (ultimo["id_curso"] + 1) if ultimo else 1


def next_id_vinculo() -> int:
    pipeline = [
        {"$unwind": "$vinculos"},
        {"$group": {"_id": None, "max_id": {"$max": "$vinculos.id_vinculo"}}},
    ]
    res = list(db.estudantes.aggregate(pipeline))
    return (res[0]["max_id"] + 1) if res and res[0]["max_id"] is not None else 1


def handle_mongo_error(exc: Exception):
    if isinstance(exc, DuplicateKeyError):
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=f"Registro duplicado: {exc.details.get('keyValue')}",
        )
    if isinstance(exc, WriteError):
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"Dados inválidos segundo o schema da coleção: {exc.details.get('errmsg', str(exc))}",
        )
    raise HTTPException(status_code=500, detail=str(exc))


def extrair_updates(dados) -> dict:
    updates = dados.model_dump(exclude_unset=True)
    if not updates:
        raise HTTPException(status_code=400, detail="Nenhum campo enviado para atualização.")
    return updates


def validar_cpf_usuario(cpf: Optional[str]):
    if cpf is not None and not db.usuarios.find_one({"cpf": cpf}):
        raise HTTPException(status_code=400, detail=f"CPF '{cpf}' não encontrado em usuarios.")


def validar_curso(id_curso: Optional[int]):
    if id_curso is not None and not db.cursos.find_one({"id_curso": id_curso}):
        raise HTTPException(status_code=400, detail=f"Curso {id_curso} não encontrado em cursos.")


# Usuários

@app.get("/usuarios", tags=["Usuários"])
def listar_usuarios():
    return [serialize_doc(u) for u in db.usuarios.find()]


@app.get("/usuarios/{cpf}", tags=["Usuários"])
def buscar_usuario(cpf: str):
    doc = db.usuarios.find_one({"cpf": cpf})
    if not doc:
        raise HTTPException(status_code=404, detail="Usuário não encontrado.")
    return serialize_doc(doc)


@app.post("/usuarios", status_code=status.HTTP_201_CREATED, tags=["Usuários"])
def criar_usuario(usuario: UsuarioCreate):
    doc = usuario.model_dump()
    doc["data_nascimento"] = to_bson_date(doc["data_nascimento"])
    try:
        db.usuarios.insert_one(doc)
    except (DuplicateKeyError, WriteError) as exc:
        handle_mongo_error(exc)
    return serialize_doc(doc)


@app.put("/usuarios/{cpf}", tags=["Usuários"])
def atualizar_usuario(cpf: str, dados: UsuarioUpdate):
    updates = extrair_updates(dados)
    if "data_nascimento" in updates:
        updates["data_nascimento"] = to_bson_date(updates["data_nascimento"])

    try:
        res = db.usuarios.update_one({"cpf": cpf}, {"$set": updates})
    except (DuplicateKeyError, WriteError) as exc:
        handle_mongo_error(exc)

    if res.matched_count == 0:
        raise HTTPException(status_code=404, detail="Usuário não encontrado.")
    return serialize_doc(db.usuarios.find_one({"cpf": cpf}))


@app.delete("/usuarios/{cpf}", tags=["Usuários"])
def deletar_usuario(cpf: str):
    res = db.usuarios.delete_one({"cpf": cpf})
    if res.deleted_count == 0:
        raise HTTPException(status_code=404, detail="Usuário não encontrado.")

    # ON DELETE SET NULL em estudantes e professores
    est_res = db.estudantes.update_many({"cpf": cpf}, {"$set": {"cpf": None}})
    prof_res = db.professores.update_many({"cpf": cpf}, {"$set": {"cpf": None}})

    return {
        "mensagem": f"Usuário {cpf} removido.",
        "on_delete_set_null": {
            "estudantes_atualizados": est_res.modified_count,
            "professores_atualizados": prof_res.modified_count,
        },
    }


# Cursos

@app.get("/cursos", tags=["Cursos"])
def listar_cursos():
    return [serialize_doc(c) for c in db.cursos.find().sort("id_curso", 1)]


@app.get("/cursos/{id_curso}", tags=["Cursos"])
def buscar_curso(id_curso: int):
    doc = db.cursos.find_one({"id_curso": id_curso})
    if not doc:
        raise HTTPException(status_code=404, detail="Curso não encontrado.")
    return serialize_doc(doc)


@app.post("/cursos", status_code=status.HTTP_201_CREATED, tags=["Cursos"])
def criar_curso(curso: CursoCreate):
    doc = curso.model_dump()
    if doc["id_curso"] is None:
        doc["id_curso"] = next_id_curso()

    try:
        db.cursos.insert_one(doc)
    except (DuplicateKeyError, WriteError) as exc:
        handle_mongo_error(exc)
    return serialize_doc(doc)


@app.put("/cursos/{id_curso}", tags=["Cursos"])
def atualizar_curso(id_curso: int, dados: CursoUpdate):
    updates = extrair_updates(dados)
    try:
        res = db.cursos.update_one({"id_curso": id_curso}, {"$set": updates})
    except (DuplicateKeyError, WriteError) as exc:
        handle_mongo_error(exc)

    if res.matched_count == 0:
        raise HTTPException(status_code=404, detail="Curso não encontrado.")
    return serialize_doc(db.cursos.find_one({"id_curso": id_curso}))


@app.delete("/cursos/{id_curso}", tags=["Cursos"])
def deletar_curso(id_curso: int):
    res = db.cursos.delete_one({"id_curso": id_curso})
    if res.deleted_count == 0:
        raise HTTPException(status_code=404, detail="Curso não encontrado.")

    # ON DELETE SET NULL nos vínculos embutidos em estudantes
    vinc_res = db.estudantes.update_many(
        {"vinculos.id_curso": id_curso},
        {"$set": {"vinculos.$[elem].id_curso": None}},
        array_filters=[{"elem.id_curso": id_curso}],
    )
    return {
        "mensagem": f"Curso {id_curso} removido.",
        "on_delete_set_null": {"estudantes_com_vinculo_atualizado": vinc_res.modified_count},
    }


# Estudantes

@app.get("/estudantes", tags=["Estudantes"])
def listar_estudantes():
    return [serialize_doc(e) for e in db.estudantes.find().sort("mat_estudante", 1)]


@app.get("/estudantes/{mat_estudante}", tags=["Estudantes"])
def buscar_estudante(mat_estudante: str):
    doc = db.estudantes.find_one({"mat_estudante": mat_estudante})
    if not doc:
        raise HTTPException(status_code=404, detail="Estudante não encontrado.")
    return serialize_doc(doc)


@app.post("/estudantes", status_code=status.HTTP_201_CREATED, tags=["Estudantes"])
def criar_estudante(estudante: EstudanteCreate):
    validar_cpf_usuario(estudante.cpf)

    doc = estudante.model_dump()
    doc["vinculos"] = []
    try:
        db.estudantes.insert_one(doc)
    except (DuplicateKeyError, WriteError) as exc:
        handle_mongo_error(exc)
    return serialize_doc(doc)


@app.put("/estudantes/{mat_estudante}", tags=["Estudantes"])
def atualizar_estudante(mat_estudante: str, dados: EstudanteUpdate):
    updates = extrair_updates(dados)
    if "cpf" in updates:
        validar_cpf_usuario(updates["cpf"])

    try:
        res = db.estudantes.update_one({"mat_estudante": mat_estudante}, {"$set": updates})
    except (DuplicateKeyError, WriteError) as exc:
        handle_mongo_error(exc)

    if res.matched_count == 0:
        raise HTTPException(status_code=404, detail="Estudante não encontrado.")
    return serialize_doc(db.estudantes.find_one({"mat_estudante": mat_estudante}))


@app.delete("/estudantes/{mat_estudante}", tags=["Estudantes"])
def deletar_estudante(mat_estudante: str):
    # Bloqueia remoção se o estudante estiver referenciado em algum plano de projeto
    if db.projetos.find_one({"planos.mat_estudante": mat_estudante}):
        raise HTTPException(
            status_code=409,
            detail="Não é possível remover o estudante: ele está vinculado a um plano em projetos.",
        )

    res = db.estudantes.delete_one({"mat_estudante": mat_estudante})
    if res.deleted_count == 0:
        raise HTTPException(status_code=404, detail="Estudante não encontrado.")

    # ON DELETE CASCADE em turmas.cursa
    turma_res = db.turmas.update_many(
        {"cursa.mat_estudante": mat_estudante},
        {"$pull": {"cursa": {"mat_estudante": mat_estudante}}},
    )
    return {
        "mensagem": f"Estudante {mat_estudante} (e seus vínculos) removido.",
        "on_delete_cascade": {"turmas_atualizadas": turma_res.modified_count},
    }


# Vínculos (embutidos em estudantes)

@app.get("/estudantes/{mat_estudante}/vinculos", tags=["Vínculos"])
def listar_vinculos_do_estudante(mat_estudante: str):
    est = db.estudantes.find_one({"mat_estudante": mat_estudante})
    if not est:
        raise HTTPException(status_code=404, detail="Estudante não encontrado.")
    return serialize_doc(est).get("vinculos", [])


@app.post("/estudantes/{mat_estudante}/vinculos", status_code=status.HTTP_201_CREATED, tags=["Vínculos"])
def adicionar_vinculo(mat_estudante: str, vinculo: VinculoCreate):
    if not db.estudantes.find_one({"mat_estudante": mat_estudante}):
        raise HTTPException(status_code=404, detail="Estudante não encontrado.")

    validar_curso(vinculo.id_curso)

    novo = vinculo.model_dump()
    if novo["id_vinculo"] is None:
        novo["id_vinculo"] = next_id_vinculo()
    elif db.estudantes.find_one({"vinculos.id_vinculo": novo["id_vinculo"]}):
        # O índice único multikey do Mongo não impede duplicidade dentro do mesmo array
        raise HTTPException(
            status_code=409,
            detail=f"Já existe um vínculo com id_vinculo={novo['id_vinculo']}.",
        )

    novo["data_entrada"] = to_bson_date(novo["data_entrada"])
    novo["data_saida"] = to_bson_date(novo["data_saida"])

    try:
        db.estudantes.update_one({"mat_estudante": mat_estudante}, {"$push": {"vinculos": novo}})
    except (DuplicateKeyError, WriteError) as exc:
        handle_mongo_error(exc)

    return serialize_doc(db.estudantes.find_one({"mat_estudante": mat_estudante}))


@app.put("/estudantes/{mat_estudante}/vinculos/{id_vinculo}", tags=["Vínculos"])
def atualizar_vinculo(mat_estudante: str, id_vinculo: int, dados: VinculoUpdate):
    updates = extrair_updates(dados)
    if "id_curso" in updates:
        validar_curso(updates["id_curso"])

    set_fields = {}
    for campo, valor in updates.items():
        if campo in ("data_entrada", "data_saida"):
            valor = to_bson_date(valor)
        set_fields[f"vinculos.$.{campo}"] = valor

    try:
        res = db.estudantes.update_one(
            {"mat_estudante": mat_estudante, "vinculos.id_vinculo": id_vinculo},
            {"$set": set_fields},
        )
    except (DuplicateKeyError, WriteError) as exc:
        handle_mongo_error(exc)

    if res.matched_count == 0:
        raise HTTPException(status_code=404, detail="Estudante ou vínculo não encontrado.")

    return serialize_doc(db.estudantes.find_one({"mat_estudante": mat_estudante}))


@app.delete("/estudantes/{mat_estudante}/vinculos/{id_vinculo}", tags=["Vínculos"])
def remover_vinculo(mat_estudante: str, id_vinculo: int):
    res = db.estudantes.update_one(
        {"mat_estudante": mat_estudante, "vinculos.id_vinculo": id_vinculo},
        {"$pull": {"vinculos": {"id_vinculo": id_vinculo}}},
    )
    if res.matched_count == 0:
        raise HTTPException(status_code=404, detail="Estudante ou vínculo não encontrado.")

    return serialize_doc(db.estudantes.find_one({"mat_estudante": mat_estudante}))
