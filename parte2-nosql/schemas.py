from datetime import date
from typing import Literal, Optional

from pydantic import BaseModel, Field

Grau = Literal["Bacharelado", "Licenciatura Plena"]
Turno = Literal["Matutino", "Vespertino", "Noturno", "Turno Indefinido"]
Nivel = Literal["Graduação", "Mestrado", "Doutorado", "Lato"]
StatusEstudante = Literal["Ativo", "Cancelada", "Formando", "Graduado"]

CPF_PATTERN = r"^[0-9]{11,13}$"


class UsuarioCreate(BaseModel):
    cpf: str = Field(..., pattern=CPF_PATTERN, examples=["33333333301"])
    nome: str = Field(..., max_length=100, examples=["Dimitri Oliveira"])
    data_nascimento: Optional[date] = Field(None, examples=["2004-05-10"])
    email: Optional[list[str]] = Field(None, examples=[["dimitri@ufs.br"]])
    telefone: Optional[list[str]] = Field(None, examples=[["79999990000"]])
    login: Optional[str] = Field(None, max_length=45, examples=["dimitri"])
    senha: Optional[str] = Field(None, max_length=32, examples=["senha123"])


class UsuarioUpdate(BaseModel):
    nome: Optional[str] = Field(None, max_length=100)
    data_nascimento: Optional[date] = None
    email: Optional[list[str]] = None
    telefone: Optional[list[str]] = None
    login: Optional[str] = Field(None, max_length=45)
    senha: Optional[str] = Field(None, max_length=32)


class CursoCreate(BaseModel):
    id_curso: Optional[int] = Field(None, description="Deixe vazio para autoincrementar (SERIAL)")
    nome: str = Field(..., max_length=100, examples=["Engenharia de Dados"])
    grau: Optional[Grau] = "Bacharelado"
    turno: Turno = "Noturno"
    campus: Optional[str] = Field(None, max_length=100, examples=["São Cristóvão"])
    nivel: Optional[Nivel] = "Graduação"


class CursoUpdate(BaseModel):
    nome: Optional[str] = Field(None, max_length=100)
    grau: Optional[Grau] = None
    turno: Optional[Turno] = None
    campus: Optional[str] = Field(None, max_length=100)
    nivel: Optional[Nivel] = None


class EstudanteCreate(BaseModel):
    mat_estudante: str = Field(..., max_length=7, examples=["E200"])
    cpf: Optional[str] = Field(None, pattern=CPF_PATTERN, examples=["33333333301"])
    mc: Optional[float] = Field(None, examples=[8.5])
    ano_ingresso: Optional[int] = Field(None, examples=[2026])


class EstudanteUpdate(BaseModel):
    cpf: Optional[str] = Field(None, pattern=CPF_PATTERN)
    mc: Optional[float] = None
    ano_ingresso: Optional[int] = None


class VinculoCreate(BaseModel):
    id_vinculo: Optional[int] = Field(None, description="Deixe vazio para autoincrementar (SERIAL)")
    id_curso: Optional[int] = Field(None, examples=[1])
    data_entrada: Optional[date] = Field(None, examples=["2026-03-01"])
    status: Optional[StatusEstudante] = "Ativo"
    data_saida: Optional[date] = None


class VinculoUpdate(BaseModel):
    id_curso: Optional[int] = None
    data_entrada: Optional[date] = None
    status: Optional[StatusEstudante] = None
    data_saida: Optional[date] = None
