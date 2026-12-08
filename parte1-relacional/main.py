from fastapi import FastAPI, HTTPException, status
from db import executar_consulta, executar_comando
from schemas import (
    UsuarioCreate, UsuarioUpdate,
    ProfessorCreate, ProfessorUpdate,
    TurmaCreate, TurmaUpdate,
    LecionaCreate, LecionaUpdate,
)

app = FastAPI(
    title="CRUD Universidade - Engenharia de Dados (Parte 1)",
    description="API REST para manipulação das tabelas usuario, professor, turma e leciona no PostgreSQL (AWS RDS).",
    version="1.0.0",
)


@app.get("/usuarios", tags=["Usuários"])
def listar_usuarios():
    return executar_consulta("SELECT * FROM universidade.usuario ORDER BY nome;")


@app.get("/usuarios/{cpf}", tags=["Usuários"])
def buscar_usuario(cpf: int):
    row = executar_consulta("SELECT * FROM universidade.usuario WHERE cpf = %s;", (cpf,), um_registro=True)
    if not row:
        raise HTTPException(status_code=404, detail="Usuário não encontrado.")
    return row


@app.post("/usuarios", status_code=status.HTTP_201_CREATED, tags=["Usuários"])
def criar_usuario(dados: UsuarioCreate):
    query = """
        INSERT INTO universidade.usuario
            (cpf, nome, data_nascimento, email, telefone, login, senha)
        VALUES (%s, %s, %s, %s, %s, %s, %s)
        RETURNING *;
    """
    return executar_comando(
        query,
        (dados.cpf, dados.nome, dados.data_nascimento, dados.email, dados.telefone, dados.login, dados.senha),
        retornar=True,
    )


@app.put("/usuarios/{cpf}", tags=["Usuários"])
def atualizar_usuario(cpf: int, dados: UsuarioUpdate):
    query = """
        UPDATE universidade.usuario
        SET nome = COALESCE(%s, nome),
            data_nascimento = COALESCE(%s, data_nascimento),
            email = COALESCE(%s, email),
            telefone = COALESCE(%s, telefone),
            login = COALESCE(%s, login),
            senha = COALESCE(%s, senha)
        WHERE cpf = %s
        RETURNING *;
    """
    res = executar_comando(
        query,
        (dados.nome, dados.data_nascimento, dados.email, dados.telefone, dados.login, dados.senha, cpf),
        retornar=True,
    )
    if not res:
        raise HTTPException(status_code=404, detail="Usuário não encontrado.")
    return res


@app.delete("/usuarios/{cpf}", tags=["Usuários"])
def deletar_usuario(cpf: int):
    linhas = executar_comando("DELETE FROM universidade.usuario WHERE cpf = %s;", (cpf,))
    if not linhas:
        raise HTTPException(status_code=404, detail="Usuário não encontrado.")
    return {"mensagem": f"Usuário {cpf} removido com sucesso."}


@app.get("/professores", tags=["Professores"])
def listar_professores():
    query = """
        SELECT p.*, u.nome
        FROM universidade.professor p
        LEFT JOIN universidade.usuario u ON u.cpf = p.cpf
        ORDER BY p.mat_professor;
    """
    return executar_consulta(query)


@app.get("/professores/{mat_professor}", tags=["Professores"])
def buscar_professor(mat_professor: str):
    row = executar_consulta(
        "SELECT * FROM universidade.professor WHERE mat_professor = %s;",
        (mat_professor,),
        um_registro=True,
    )
    if not row:
        raise HTTPException(status_code=404, detail="Professor não encontrado.")
    return row


@app.post("/professores", status_code=status.HTTP_201_CREATED, tags=["Professores"])
def criar_professor(dados: ProfessorCreate):
    query = """
        INSERT INTO universidade.professor
            (mat_professor, cpf, departamento, formacao, data_admissao, tipo_jornada_trabalho, salario)
        VALUES (%s, %s, %s, %s, %s, %s, %s)
        RETURNING *;
    """
    depto = dados.departamento.upper() if dados.departamento else None
    return executar_comando(
        query,
        (dados.mat_professor, dados.cpf, depto, dados.formacao, dados.data_admissao, dados.tipo_jornada_trabalho, dados.salario),
        retornar=True,
    )


@app.put("/professores/{mat_professor}", tags=["Professores"])
def atualizar_professor(mat_professor: str, dados: ProfessorUpdate):
    query = """
        UPDATE universidade.professor
        SET cpf = COALESCE(%s, cpf),
            departamento = COALESCE(%s, departamento),
            formacao = COALESCE(%s, formacao),
            data_admissao = COALESCE(%s, data_admissao),
            tipo_jornada_trabalho = COALESCE(%s, tipo_jornada_trabalho),
            salario = COALESCE(%s, salario)
        WHERE mat_professor = %s
        RETURNING *;
    """
    depto = dados.departamento.upper() if dados.departamento else None
    res = executar_comando(
        query,
        (dados.cpf, depto, dados.formacao, dados.data_admissao, dados.tipo_jornada_trabalho, dados.salario, mat_professor),
        retornar=True,
    )
    if not res:
        raise HTTPException(status_code=404, detail="Professor não encontrado.")
    return res


@app.delete("/professores/{mat_professor}", tags=["Professores"])
def deletar_professor(mat_professor: str):
    linhas = executar_comando("DELETE FROM universidade.professor WHERE mat_professor = %s;", (mat_professor,))
    if not linhas:
        raise HTTPException(status_code=404, detail="Professor não encontrado.")
    return {"mensagem": f"Professor {mat_professor} removido com sucesso."}



@app.get("/turmas", tags=["Turmas"])
def listar_turmas():
    query = """
        SELECT t.*, d.nome AS disciplina
        FROM universidade.turma t
        JOIN universidade.disciplina d ON d.cod_disc = t.cod_disc
        ORDER BY t.id_turma;
    """
    return executar_consulta(query)


@app.get("/turmas/{id_turma}", tags=["Turmas"])
def buscar_turma(id_turma: int):
    row = executar_consulta("SELECT * FROM universidade.turma WHERE id_turma = %s;", (id_turma,), um_registro=True)
    if not row:
        raise HTTPException(status_code=404, detail="Turma não encontrada.")
    return row


@app.post("/turmas", status_code=status.HTTP_201_CREATED, tags=["Turmas"])
def criar_turma(dados: TurmaCreate):
    query = """
        INSERT INTO universidade.turma (cod_disc, numero, ano, semestre)
        VALUES (%s, %s, %s, %s)
        RETURNING *;
    """
    return executar_comando(
        query,
        (dados.cod_disc.upper(), dados.numero, dados.ano, dados.semestre),
        retornar=True,
    )


@app.put("/turmas/{id_turma}", tags=["Turmas"])
def atualizar_turma(id_turma: int, dados: TurmaUpdate):
    query = """
        UPDATE universidade.turma
        SET cod_disc = COALESCE(%s, cod_disc),
            numero = COALESCE(%s, numero),
            ano = COALESCE(%s, ano),
            semestre = COALESCE(%s, semestre)
        WHERE id_turma = %s
        RETURNING *;
    """
    cod_disc = dados.cod_disc.upper() if dados.cod_disc else None
    res = executar_comando(query, (cod_disc, dados.numero, dados.ano, dados.semestre, id_turma), retornar=True)
    if not res:
        raise HTTPException(status_code=404, detail="Turma não encontrada.")
    return res


@app.delete("/turmas/{id_turma}", tags=["Turmas"])
def deletar_turma(id_turma: int):
    linhas = executar_comando("DELETE FROM universidade.turma WHERE id_turma = %s;", (id_turma,))
    if not linhas:
        raise HTTPException(status_code=404, detail="Turma não encontrada.")
    return {"mensagem": f"Turma {id_turma} removida com sucesso."}



@app.get("/leciona", tags=["Leciona"])
def listar_leciona():
    query = """
        SELECT l.id_turma, t.cod_disc, t.ano, t.semestre, l.mat_professor, u.nome AS professor
        FROM universidade.leciona l
        JOIN universidade.turma t ON t.id_turma = l.id_turma
        JOIN universidade.professor p ON p.mat_professor = l.mat_professor
        LEFT JOIN universidade.usuario u ON u.cpf = p.cpf
        ORDER BY l.id_turma, l.mat_professor;
    """
    return executar_consulta(query)


@app.post("/leciona", status_code=status.HTTP_201_CREATED, tags=["Leciona"])
def criar_leciona(dados: LecionaCreate):
    query = """
        INSERT INTO universidade.leciona (id_turma, mat_professor)
        VALUES (%s, %s)
        RETURNING *;
    """
    return executar_comando(query, (dados.id_turma, dados.mat_professor), retornar=True)


@app.put("/leciona/{id_turma}/{mat_professor}", tags=["Leciona"])
def atualizar_leciona(id_turma: int, mat_professor: str, dados: LecionaUpdate):
    novo_id = dados.novo_id_turma if dados.novo_id_turma is not None else id_turma
    nova_mat = dados.nova_mat_professor if dados.nova_mat_professor is not None else mat_professor
    query = """
        UPDATE universidade.leciona
        SET id_turma = %s, mat_professor = %s
        WHERE id_turma = %s AND mat_professor = %s
        RETURNING *;
    """
    res = executar_comando(query, (novo_id, nova_mat, id_turma, mat_professor), retornar=True)
    if not res:
        raise HTTPException(status_code=404, detail="Vínculo não encontrado.")
    return res


@app.delete("/leciona/{id_turma}/{mat_professor}", tags=["Leciona"])
def deletar_leciona(id_turma: int, mat_professor: str):
    linhas = executar_comando(
        "DELETE FROM universidade.leciona WHERE id_turma = %s AND mat_professor = %s;",
        (id_turma, mat_professor),
    )
    if not linhas:
        raise HTTPException(status_code=404, detail="Vínculo não encontrado.")
    return {"mensagem": f"Vínculo ({id_turma}, {mat_professor}) removido com sucesso."}