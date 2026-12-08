from datetime import date
from typing import List, Optional, Literal
from pydantic import BaseModel, Field

TipoFormacao = Literal["Graduação", "Especialização", "Mestrado", "Doutorado"]
TipoJornada = Literal["20h", "40h", "DE"]


class UsuarioCreate(BaseModel):
    cpf: int = Field(..., examples=[22222222214])
    nome: str = Field(..., max_length=100, examples=["Prof Novo"])
    data_nascimento: Optional[date] = Field(None, examples=["1985-05-10"])
    email: Optional[List[str]] = Field(None, examples=[["prof.novo@ufs.br"]])
    telefone: Optional[List[str]] = Field(None, examples=[["79999998888"]])
    login: Optional[str] = Field(None, max_length=45, examples=["profnovo"])
    senha: Optional[str] = Field(None, max_length=32, examples=["senha123"])


class UsuarioUpdate(BaseModel):
    nome: Optional[str] = Field(None, max_length=100, examples=["Prof Novo"])
    data_nascimento: Optional[date] = Field(None, examples=["1985-05-10"])
    email: Optional[List[str]] = Field(None, examples=[["prof.novo@ufs.br"]])
    telefone: Optional[List[str]] = Field(None, examples=[["79999998888"]])
    login: Optional[str] = Field(None, max_length=45, examples=["profnovo"])
    senha: Optional[str] = Field(None, max_length=32, examples=["senha123"])


class ProfessorCreate(BaseModel):
    mat_professor: str = Field(..., max_length=7, examples=["P1600"])
    cpf: Optional[int] = Field(None, examples=[22222222214])
    departamento: Optional[str] = Field(None, max_length=5, examples=["DCOMP"])
    formacao: Optional[TipoFormacao] = Field(None, examples=["Doutorado"])
    data_admissao: Optional[date] = Field(None, examples=["2024-02-01"])
    tipo_jornada_trabalho: Optional[TipoJornada] = Field(None, examples=["DE"])
    salario: Optional[float] = Field(None, examples=[6500.0])


class ProfessorUpdate(BaseModel):
    cpf: Optional[int] = Field(None, examples=[22222222214])
    departamento: Optional[str] = Field(None, max_length=5, examples=["DCOMP"])
    formacao: Optional[TipoFormacao] = Field(None, examples=["Doutorado"])
    data_admissao: Optional[date] = Field(None, examples=["2024-02-01"])
    tipo_jornada_trabalho: Optional[TipoJornada] = Field(None, examples=["DE"])
    salario: Optional[float] = Field(None, examples=[6500.0])


class TurmaCreate(BaseModel):
    cod_disc: str = Field(..., max_length=8, examples=["COMP0311"])
    numero: Optional[int] = Field(None, examples=[3])
    ano: Optional[int] = Field(None, examples=[2019])
    semestre: Optional[int] = Field(None, examples=[1])


class TurmaUpdate(BaseModel):
    cod_disc: Optional[str] = Field(None, max_length=8, examples=["COMP0311"])
    numero: Optional[int] = Field(None, examples=[3])
    ano: Optional[int] = Field(None, examples=[2019])
    semestre: Optional[int] = Field(None, examples=[1])


class LecionaCreate(BaseModel):
    id_turma: int = Field(..., examples=[28])
    mat_professor: str = Field(..., max_length=7, examples=["P1600"])


class LecionaUpdate(BaseModel):
    novo_id_turma: Optional[int] = None
    nova_mat_professor: Optional[str] = Field(None, max_length=7, examples=["P1600"])