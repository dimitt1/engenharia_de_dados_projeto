from pymongo import ASCENDING

from db import get_db

CPF_PATTERN = "^[0-9]{11,13}$"

COLECOES = [
    "usuarios",
    "professores",
    "departamentos",
    "cursos",
    "estudantes",
    "disciplinas",
    "semestres",
    "salas",
    "horarios",
    "turmas",
    "projetos",
    "usuario",  # coleção de teste inicial, caso ainda exista
]


def limpar_colecoes(db):
    existentes = set(db.list_collection_names())
    for nome in COLECOES:
        if nome in existentes:
            db.drop_collection(nome)


def criar_schema(db):
    limpar_colecoes(db)

    db.create_collection(
        "usuarios",
        validator={
            "$jsonSchema": {
                "bsonType": "object",
                "required": ["cpf", "nome"],
                "properties": {
                    "cpf": {"bsonType": "string", "pattern": CPF_PATTERN},
                    "nome": {"bsonType": "string", "maxLength": 100},
                    "data_nascimento": {"bsonType": ["date", "null"]},
                    "email": {"bsonType": ["array", "null"], "items": {"bsonType": "string"}},
                    "telefone": {"bsonType": ["array", "null"], "items": {"bsonType": "string"}},
                    "login": {"bsonType": ["string", "null"], "maxLength": 45},
                    "senha": {"bsonType": ["string", "null"], "maxLength": 32},
                },
            }
        },
    )
    db.usuarios.create_index([("cpf", ASCENDING)], unique=True, name="pk_usuario_cpf")
    # partialFilterExpression permite vários documentos com valor null, como no PostgreSQL
    db.usuarios.create_index(
        [("login", ASCENDING)],
        unique=True,
        partialFilterExpression={"login": {"$type": "string"}},
        name="uq_usuario_login",
    )

    db.create_collection(
        "professores",
        validator={
            "$jsonSchema": {
                "bsonType": "object",
                "required": ["mat_professor"],
                "properties": {
                    "mat_professor": {"bsonType": "string", "maxLength": 7},
                    "cpf": {"bsonType": ["string", "null"], "pattern": CPF_PATTERN},
                    "departamento": {"bsonType": ["string", "null"], "maxLength": 5},
                    "formacao": {
                        "enum": ["Graduação", "Especialização", "Mestrado", "Doutorado", None]
                    },
                    "data_admissao": {"bsonType": ["date", "null"]},
                    "tipo_jornada_trabalho": {"enum": ["20h", "40h", "DE", None]},
                    "salario": {"bsonType": ["number", "null"]},
                },
            }
        },
    )
    db.professores.create_index([("mat_professor", ASCENDING)], unique=True, name="pk_professor")
    db.professores.create_index(
        [("cpf", ASCENDING)],
        unique=True,
        partialFilterExpression={"cpf": {"$type": "string"}},
        name="uq_professor_cpf",
    )

    db.create_collection(
        "departamentos",
        validator={
            "$jsonSchema": {
                "bsonType": "object",
                "required": ["cod_depto", "nome"],
                "properties": {
                    "cod_depto": {"bsonType": "string", "maxLength": 5},
                    "nome": {"bsonType": "string", "maxLength": 50},
                    "chefe": {"bsonType": ["string", "null"], "maxLength": 7},
                    "orcamento": {
                        "bsonType": ["number", "null"],
                        "minimum": 0,
                        "exclusiveMinimum": True,
                    },
                    "comissal": {"bsonType": ["number", "null"]},
                },
            }
        },
    )
    db.departamentos.create_index([("cod_depto", ASCENDING)], unique=True, name="pk_departamento")

    db.create_collection(
        "cursos",
        validator={
            "$jsonSchema": {
                "bsonType": "object",
                "required": ["id_curso", "nome", "turno"],
                "properties": {
                    "id_curso": {"bsonType": "int"},
                    "nome": {"bsonType": "string", "maxLength": 100},
                    "grau": {"enum": ["Bacharelado", "Licenciatura Plena", None]},
                    "turno": {"enum": ["Matutino", "Vespertino", "Noturno", "Turno Indefinido"]},
                    "campus": {"bsonType": ["string", "null"], "maxLength": 100},
                    "nivel": {"enum": ["Graduação", "Mestrado", "Doutorado", "Lato", None]},
                },
            }
        },
    )
    db.cursos.create_index([("id_curso", ASCENDING)], unique=True, name="pk_curso")
    db.cursos.create_index(
        [
            ("nome", ASCENDING),
            ("turno", ASCENDING),
            ("campus", ASCENDING),
            ("nivel", ASCENDING),
        ],
        unique=True,
        name="uq_curso",
    )

    db.create_collection(
        "estudantes",
        validator={
            "$jsonSchema": {
                "bsonType": "object",
                "required": ["mat_estudante"],
                "properties": {
                    "mat_estudante": {"bsonType": "string", "maxLength": 7},
                    "cpf": {"bsonType": ["string", "null"], "pattern": CPF_PATTERN},
                    "mc": {"bsonType": ["number", "null"]},
                    "ano_ingresso": {"bsonType": ["int", "null"]},
                    "vinculos": {
                        "bsonType": "array",
                        "items": {
                            "bsonType": "object",
                            "required": ["id_vinculo"],
                            "properties": {
                                "id_vinculo": {"bsonType": "int"},
                                "id_curso": {"bsonType": ["int", "null"]},
                                "data_entrada": {"bsonType": ["date", "null"]},
                                "status": {
                                    "enum": ["Ativo", "Cancelada", "Formando", "Graduado", None]
                                },
                                "data_saida": {"bsonType": ["date", "null"]},
                            },
                        },
                    },
                },
            }
        },
    )
    db.estudantes.create_index([("mat_estudante", ASCENDING)], unique=True, name="pk_estudante")
    db.estudantes.create_index(
        [("cpf", ASCENDING)],
        unique=True,
        partialFilterExpression={"cpf": {"$type": "string"}},
        name="uq_estudante_cpf",
    )
    db.estudantes.create_index(
        [("vinculos.id_vinculo", ASCENDING)],
        unique=True,
        partialFilterExpression={"vinculos.id_vinculo": {"$exists": True}},
        name="pk_vinculo",
    )

    db.create_collection(
        "disciplinas",
        validator={
            "$jsonSchema": {
                "bsonType": "object",
                "required": ["cod_disc", "nome"],
                "properties": {
                    "cod_disc": {"bsonType": "string", "maxLength": 8},
                    "nome": {"bsonType": "string", "maxLength": 40},
                    "pre_req": {"bsonType": ["string", "null"], "maxLength": 8},
                    "creditos": {"bsonType": ["int", "null"], "minimum": 1, "maximum": 11},
                    "depto_responsavel": {"bsonType": ["string", "null"], "maxLength": 5},
                },
            }
        },
    )
    db.disciplinas.create_index([("cod_disc", ASCENDING)], unique=True, name="pk_disciplina")

    db.create_collection(
        "semestres",
        validator={
            "$jsonSchema": {
                "bsonType": "object",
                "required": ["ano", "semestre"],
                "properties": {
                    "ano": {"bsonType": "int"},
                    "semestre": {"bsonType": "int"},
                    "data_inicio": {"bsonType": ["date", "null"]},
                    "data_fim": {"bsonType": ["date", "null"]},
                },
            }
        },
    )
    db.semestres.create_index(
        [("ano", ASCENDING), ("semestre", ASCENDING)],
        unique=True,
        name="pk_semestre",
    )

    db.create_collection(
        "salas",
        validator={
            "$jsonSchema": {
                "bsonType": "object",
                "required": ["id_sala"],
                "properties": {
                    "id_sala": {"bsonType": "int"},
                    "descricao": {"bsonType": ["string", "null"]},
                },
            }
        },
    )
    db.salas.create_index([("id_sala", ASCENDING)], unique=True, name="pk_sala")

    db.create_collection(
        "horarios",
        validator={
            "$jsonSchema": {
                "bsonType": "object",
                "required": ["id_horario", "dia", "slot"],
                "properties": {
                    "id_horario": {"bsonType": "int"},
                    "dia": {"bsonType": "string", "maxLength": 15},
                    "slot": {"bsonType": "int"},
                },
            }
        },
    )
    db.horarios.create_index([("id_horario", ASCENDING)], unique=True, name="pk_horario")

    db.create_collection(
        "turmas",
        validator={
            "$jsonSchema": {
                "bsonType": "object",
                "required": ["id_turma", "cod_disc"],
                "properties": {
                    "id_turma": {"bsonType": "int"},
                    "cod_disc": {"bsonType": "string", "maxLength": 8},
                    "numero": {"bsonType": ["int", "null"]},
                    "ano": {"bsonType": ["int", "null"]},
                    "semestre": {"bsonType": ["int", "null"]},
                    "professores": {
                        "bsonType": "array",
                        "uniqueItems": True,
                        "items": {"bsonType": "string", "maxLength": 7},
                    },
                    "alocacoes": {
                        "bsonType": "array",
                        "items": {
                            "bsonType": "object",
                            "required": ["id_horario"],
                            "properties": {
                                "id_horario": {"bsonType": "int"},
                                "id_sala": {"bsonType": ["int", "null"]},
                            },
                        },
                    },
                    "cursa": {
                        "bsonType": "array",
                        "items": {
                            "bsonType": "object",
                            "required": ["mat_estudante"],
                            "properties": {
                                "mat_estudante": {"bsonType": "string", "maxLength": 7},
                                "nota": {"bsonType": ["number", "null"]},
                            },
                        },
                    },
                },
            }
        },
    )
    db.turmas.create_index([("id_turma", ASCENDING)], unique=True, name="pk_turma")
    db.turmas.create_index(
        [
            ("cod_disc", ASCENDING),
            ("numero", ASCENDING),
            ("semestre", ASCENDING),
            ("ano", ASCENDING),
        ],
        unique=True,
        name="uq_turma",
    )
    db.turmas.create_index(
        [("alocacoes.id_horario", ASCENDING), ("alocacoes.id_sala", ASCENDING)],
        unique=True,
        partialFilterExpression={"alocacoes.id_horario": {"$exists": True}},
        name="uq_alocacao",
    )

    db.create_collection(
        "projetos",
        validator={
            "$jsonSchema": {
                "bsonType": "object",
                "required": ["id_projeto"],
                "properties": {
                    "id_projeto": {"bsonType": "int"},
                    "descricao": {"bsonType": ["string", "null"]},
                    "planos": {
                        "bsonType": "array",
                        "items": {
                            "bsonType": "object",
                            "required": ["mat_estudante", "ano"],
                            "properties": {
                                "mat_professor": {"bsonType": ["string", "null"], "maxLength": 7},
                                "mat_estudante": {"bsonType": "string", "maxLength": 7},
                                "ano": {"bsonType": "int"},
                            },
                        },
                    },
                },
            }
        },
    )
    db.projetos.create_index([("id_projeto", ASCENDING)], unique=True, name="pk_projeto")
    db.projetos.create_index(
        [("planos.mat_estudante", ASCENDING), ("planos.ano", ASCENDING)],
        unique=True,
        partialFilterExpression={"planos.mat_estudante": {"$exists": True}},
        name="pk_plano",
    )


def main():
    client, db = get_db()
    try:
        criar_schema(db)
        print("Coleções e índices criados:")
        print(sorted(db.list_collection_names()))
    finally:
        client.close()


if __name__ == "__main__":
    main()
