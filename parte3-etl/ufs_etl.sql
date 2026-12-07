BEGIN;

CREATE TABLE IF NOT EXISTS dw.stg_ufs_unidades (
  id_unidade text, nome text, sigla text, sigla_academica text,
  id_unidade_responsavel text, unidade_responsavel text,
  id_unidade_gestora text, unidade_gestora text,
  id_gestora_academica text, unidade_gestora_academica text,
  tipo_organizacional text, tipo_academica text
);
CREATE TABLE IF NOT EXISTS dw.stg_ufs_componentes (
  id_componente text, nivel text, tipo_componente text, codigo text, nome text,
  departamento text, codigo_antigo text, ch_total text, cr_total text,
  ch_aula text, ch_laboratorio text, ch_estagio text, ch_dedicada_docente text,
  ch_ead text, equivalencia text, pre_requisito text, co_requisito text,
  ementa text, bibliografia text, curso text, ativo text, num_unidades text,
  tem_orientador text, aceita_subturma text, permite_horario_flexivel text,
  permite_horario_docente_flexivel text, conteudo_variavel text,
  eminentemente_pratica text
);
CREATE TABLE IF NOT EXISTS dw.stg_ufs_docentes (
  siape text, nome text, tipo_jornada_trabalho text, formacao text,
  vinculo text, categoria text, classe_funcional text, lotacao text,
  data_admissao text
);
CREATE TABLE IF NOT EXISTS dw.stg_ufs_turmas (
  componente_curricular text, codigo_componente text, codigo_turma text,
  campus_turma text, local text, ano text, periodo text, data_inicio text,
  data_fim text, docentes text, descricao_horario text, total_solicitacoes text,
  capacidade_aluno text, matriculados text, tipo text, data_consolidacao text,
  situacao_turma text, modalidade_educacao text
);

CREATE OR REPLACE FUNCTION dw.carregar_ufs() RETURNS void
LANGUAGE plpgsql
AS $$
BEGIN
  IF NOT EXISTS (SELECT 1 FROM dw.stg_ufs_unidades)
     OR NOT EXISTS (SELECT 1 FROM dw.stg_ufs_componentes)
     OR NOT EXISTS (SELECT 1 FROM dw.stg_ufs_docentes)
     OR NOT EXISTS (SELECT 1 FROM dw.stg_ufs_turmas) THEN
    RAISE EXCEPTION 'A carga UFS exige dados nas quatro tabelas de estagio';
  END IF;

  IF EXISTS (
    SELECT 1 FROM dw.stg_ufs_turmas
    WHERE coalesce(codigo_componente,'') LIKE '%|%'
       OR coalesce(codigo_turma,'') LIKE '%|%'
       OR coalesce(campus_turma,'') LIKE '%|%'
  ) THEN
    RAISE EXCEPTION 'O delimitador | ocorre em campo da chave natural';
  END IF;

  INSERT INTO dw.dim_departamento (sigla,nome)
  SELECT upper(trim(sigla)), min(trim(nome))
  FROM dw.stg_ufs_unidades
  WHERE nullif(trim(sigla),'') IS NOT NULL
    AND nullif(trim(nome),'') IS NOT NULL
  GROUP BY upper(trim(sigla))
  ON CONFLICT(sigla) DO UPDATE SET nome=EXCLUDED.nome;

  INSERT INTO dw.dim_professor(nome,sk_departamento_lotacao,formacao,tipo_jornada_trabalho)
  SELECT DISTINCT dw.normalizar_chave(d.nome),
         CASE WHEN u.n_siglas=1 THEN u.sk_departamento ELSE 0 END,
         coalesce(nullif(dw.normalizar_chave(d.formacao),''),'NAO INFORMADO'),
         CASE dw.normalizar_chave(d.tipo_jornada_trabalho)
           WHEN '20 HORAS SEMANAIS' THEN '20H'
           WHEN '40 HORAS SEMANAIS' THEN '40H'
           WHEN 'DEDICACAO EXCLUSIVA' THEN 'DE'
           ELSE NULL
         END
  FROM dw.stg_ufs_docentes d
  LEFT JOIN LATERAL (
    SELECT count(DISTINCT dep.sigla) n_siglas,min(dep.sk_departamento) sk_departamento
    FROM dw.stg_ufs_unidades u
    JOIN dw.dim_departamento dep ON dep.sigla=upper(trim(u.sigla))
    WHERE dw.normalizar_chave(u.nome)=dw.normalizar_chave(d.lotacao)
  ) u ON true
  WHERE nullif(trim(d.nome),'') IS NOT NULL
    AND dw.normalizar_chave(d.nome)<>'NAO INFORMADO'
  ON CONFLICT(nome,sk_departamento_lotacao,formacao) DO UPDATE
    SET tipo_jornada_trabalho=coalesce(EXCLUDED.tipo_jornada_trabalho,
                                        dw.dim_professor.tipo_jornada_trabalho);

  IF EXISTS (
    SELECT codigo FROM (
      SELECT upper(trim(c.codigo)) codigo,
             dw.normalizar_chave(c.nome) nome,
             coalesce(dep.sk_departamento,0) dep,
             nullif(trim(c.cr_total),'')::integer creditos
      FROM dw.stg_ufs_componentes c
      LEFT JOIN dw.dim_departamento dep ON dep.sigla=upper(trim(c.departamento))
      WHERE upper(trim(c.nivel))='G'
        AND nullif(trim(c.codigo),'') IS NOT NULL
        AND nullif(trim(c.nome),'') IS NOT NULL
      GROUP BY upper(trim(c.codigo)),dw.normalizar_chave(c.nome),
               coalesce(dep.sk_departamento,0),nullif(trim(c.cr_total),'')::integer
    ) x GROUP BY codigo HAVING count(*)>1
  ) THEN
    RAISE EXCEPTION 'Codigo de componente G possui atributos conflitantes';
  END IF;

  INSERT INTO dw.dim_disciplina(codigo,nome,sk_departamento,cr_total)
  SELECT upper(trim(c.codigo)),min(trim(c.nome)),coalesce(min(dep.sk_departamento),0),
         min(nullif(trim(c.cr_total),'')::integer)
  FROM dw.stg_ufs_componentes c
  LEFT JOIN dw.dim_departamento dep ON dep.sigla=upper(trim(c.departamento))
  WHERE upper(trim(c.nivel))='G'
    AND nullif(trim(c.codigo),'') IS NOT NULL
    AND nullif(trim(c.nome),'') IS NOT NULL
    AND dw.normalizar_chave(c.codigo)<>'NAO INFORMADO'
  GROUP BY upper(trim(c.codigo))
  ON CONFLICT(codigo) DO UPDATE SET
    nome=coalesce(nullif(EXCLUDED.nome,''),dw.dim_disciplina.nome),
    sk_departamento=CASE WHEN EXCLUDED.sk_departamento<>0 THEN EXCLUDED.sk_departamento
                         ELSE dw.dim_disciplina.sk_departamento END,
    cr_total=coalesce(EXCLUDED.cr_total,dw.dim_disciplina.cr_total);

  DROP TABLE IF EXISTS pg_temp.tmp_ufs_catalogo;
  CREATE TEMP TABLE tmp_ufs_catalogo ON COMMIT DROP AS
  SELECT upper(trim(c.codigo)) codigo,upper(trim(c.nivel)) nivel,
         dw.normalizar_chave(c.nome) nome_norm,trim(c.nome) nome,
         upper(trim(c.departamento)) departamento,
         nullif(trim(c.cr_total),'')::integer cr_total,
         count(*) OVER(PARTITION BY upper(trim(c.codigo))) qtd_codigo
  FROM dw.stg_ufs_componentes c
  WHERE nullif(trim(c.codigo),'') IS NOT NULL AND nullif(trim(c.nome),'') IS NOT NULL;
  CREATE INDEX tmp_ufs_catalogo_codigo_idx ON tmp_ufs_catalogo(codigo);
  ANALYZE tmp_ufs_catalogo;

  DROP TABLE IF EXISTS pg_temp.tmp_ufs_ofertas;
  CREATE TEMP TABLE tmp_ufs_ofertas ON COMMIT DROP AS
  WITH entrada AS (
    SELECT t.*,nullif(trim(t.codigo_componente),'') codigo_origem,
           nullif(trim(t.componente_curricular),'') nome_origem,
           nullif(trim(t.codigo_turma),'') turma_origem,
           nullif(trim(t.ano),'')::integer ano_int,
           nullif(trim(t.periodo),'')::integer periodo_int,
           coalesce(nullif(dw.normalizar_chave(t.campus_turma),''),'NAO INFORMADO') campus_norm,
           dw.normalizar_chave(t.componente_curricular) nome_norm
    FROM dw.stg_ufs_turmas t
    WHERE upper(trim(t.situacao_turma)) IN('CONSOLIDADA','ABERTA')
      AND nullif(trim(t.ano),'')::integer BETWEEN 2020 AND 2026
      AND nullif(trim(t.codigo_componente),'') IS NOT NULL
      AND nullif(trim(t.codigo_turma),'') IS NOT NULL
  ),
  classificacao AS (
    SELECT e.*,cat.codigo codigo_catalogo,cat.nome nome_catalogo,
           cat.departamento sigla_departamento,cat.cr_total,
           cat.qtd_codigo,cat.qtd_graduacao,cat.qtd_nome,cat.qtd_nome_graduacao
    FROM entrada e
    LEFT JOIN LATERAL (
      SELECT min(c.codigo) FILTER(WHERE c.nivel='G' AND
                      (c.qtd_codigo=1 OR c.nome_norm=e.nome_norm)) codigo,
             min(c.nome) FILTER(WHERE c.nivel='G' AND
                      (c.qtd_codigo=1 OR c.nome_norm=e.nome_norm)) nome,
             min(c.departamento) FILTER(WHERE c.nivel='G' AND
                      (c.qtd_codigo=1 OR c.nome_norm=e.nome_norm)) departamento,
             min(c.cr_total) FILTER(WHERE c.nivel='G' AND
                      (c.qtd_codigo=1 OR c.nome_norm=e.nome_norm)) cr_total,
             count(*) qtd_codigo,
             count(*) FILTER(WHERE c.nivel='G') qtd_graduacao,
             count(*) FILTER(WHERE c.nome_norm=e.nome_norm) qtd_nome,
             count(*) FILTER(WHERE c.nivel='G' AND c.nome_norm=e.nome_norm)
               qtd_nome_graduacao
      FROM tmp_ufs_catalogo c
      WHERE c.codigo=upper(trim(e.codigo_origem))
    ) cat ON true
  ),
  elegiveis AS (
    SELECT c.*,
      CASE WHEN c.qtd_codigo=1 AND c.qtd_graduacao=1 THEN c.codigo_catalogo
           WHEN c.qtd_codigo>1 AND c.qtd_nome=1 AND c.qtd_nome_graduacao=1
             THEN c.codigo_catalogo END codigo_grad
    FROM classificacao c
  ),
  base AS (
    SELECT e.*,concat(e.ano_int,'|',e.periodo_int,'|',
             dw.normalizar_chave(e.codigo_grad),'|',
             dw.normalizar_chave(e.turma_origem),'|',e.campus_norm) chave_base
    FROM elegiveis e WHERE e.codigo_grad IS NOT NULL
  )
  SELECT b.codigo_grad codigo,b.nome_catalogo nome_disciplina,b.sigla_departamento,
         b.cr_total,b.ano_int ano,b.periodo_int periodo,b.turma_origem,
         b.campus_norm,b.data_inicio,b.descricao_horario,b.docentes,
         nullif(trim(b.matriculados),'')::integer num_matriculados,
         CASE
           WHEN b.ano_int=2020 AND b.periodo_int=1
            AND dw.normalizar_chave(b.codigo_grad) IN('EDSAU0012','EDSAU0019')
            AND dw.normalizar_chave(b.turma_origem)='TURMA 01'
            AND b.campus_norm=dw.normalizar_chave(
                'Campus Universitario Prof. Antonio Garcia Filho')
             THEN b.chave_base||'|'||coalesce(
               to_char(CASE WHEN trim(b.data_inicio) ~ '^[0-9]{4}-[0-9]{2}-[0-9]{2}$' THEN trim(b.data_inicio)::date WHEN trim(b.data_inicio) ~ '^[0-9]{2}/[0-9]{2}/[0-9]{4}$' THEN to_date(trim(b.data_inicio),'DD/MM/YYYY') END,'YYYY-MM-DD'),'DATA_AUSENTE')
           WHEN b.ano_int=2021 AND b.periodo_int=1
            AND dw.normalizar_chave(b.codigo_grad)='QUI0068'
            AND dw.normalizar_chave(b.turma_origem)='TURMA 05'
            AND b.campus_norm=dw.normalizar_chave(
                'Fundacao Universidade Federal de Sergipe')
             THEN b.chave_base||'|'||coalesce(
               dw.normalizar_chave(b.descricao_horario),'HORARIO_AUSENTE')
           ELSE b.chave_base
         END chave_turma
  FROM base b;

  IF EXISTS(SELECT chave_turma FROM tmp_ufs_ofertas GROUP BY chave_turma HAVING count(*)>1)
    THEN RAISE EXCEPTION 'Chave natural UFS duplicada apos aplicar discriminadores'; END IF;

  INSERT INTO dw.dim_semestre(ano,periodo)
  SELECT DISTINCT ano,periodo FROM tmp_ufs_ofertas
  ON CONFLICT(ano,periodo) DO NOTHING;

  DROP TABLE IF EXISTS pg_temp.tmp_ufs_docentes_chave;
  CREATE TEMP TABLE tmp_ufs_docentes_chave ON COMMIT DROP AS
  SELECT DISTINCT o.chave_turma,dw.normalizar_chave(trim(x.nome)) nome
  FROM tmp_ufs_ofertas o
  CROSS JOIN LATERAL regexp_split_to_table(coalesce(o.docentes,''),',') x(nome)
  WHERE nullif(trim(x.nome),'') IS NOT NULL;

  DROP TABLE IF EXISTS pg_temp.tmp_ufs_vinculos;
  CREATE TEMP TABLE tmp_ufs_vinculos ON COMMIT DROP AS
  SELECT n.chave_turma,
         CASE WHEN p.qtd_conhecidos=1 THEN p.sk_conhecido
              WHEN p.qtd_candidatos=1 THEN p.sk_unico ELSE 0 END sk_professor
  FROM tmp_ufs_docentes_chave n
  LEFT JOIN LATERAL (
    SELECT count(*) FILTER(WHERE d.sk_professor<>0) qtd_conhecidos,
           min(d.sk_professor) FILTER(WHERE d.sk_professor<>0) sk_conhecido,
           count(*) qtd_candidatos,min(d.sk_professor) sk_unico
    FROM dw.dim_professor d WHERE d.nome=n.nome
  ) p ON true;

  DROP TABLE IF EXISTS pg_temp.tmp_ufs_professor_referencia;
  CREATE TEMP TABLE tmp_ufs_professor_referencia ON COMMIT DROP AS
  SELECT o.chave_turma,
         coalesce(min(v.sk_professor) FILTER(WHERE v.sk_professor<>0),0) sk_professor
  FROM tmp_ufs_ofertas o LEFT JOIN tmp_ufs_vinculos v USING(chave_turma)
  GROUP BY o.chave_turma;

  INSERT INTO dw.fato_turmas(
    origem,chave_turma,sk_professor,sk_disciplina,sk_departamento,sk_semestre,
    num_matriculados,media_notas,num_aprovados,num_reprovados
  )
  SELECT 'UFS',o.chave_turma,p.sk_professor,d.sk_disciplina,d.sk_departamento,
         s.sk_semestre,o.num_matriculados,NULL,NULL,NULL
  FROM tmp_ufs_ofertas o
  JOIN dw.dim_disciplina d ON d.codigo=o.codigo
  JOIN dw.dim_semestre s ON s.ano=o.ano AND s.periodo=o.periodo
  JOIN tmp_ufs_professor_referencia p USING(chave_turma)
  ON CONFLICT(origem,chave_turma) DO UPDATE SET
    sk_professor=EXCLUDED.sk_professor,sk_disciplina=EXCLUDED.sk_disciplina,
    sk_departamento=EXCLUDED.sk_departamento,sk_semestre=EXCLUDED.sk_semestre,
    num_matriculados=EXCLUDED.num_matriculados,media_notas=NULL,
    num_aprovados=NULL,num_reprovados=NULL;

  DELETE FROM dw.turma_professor_adicional a
  USING dw.fato_turmas f,tmp_ufs_ofertas o
  WHERE a.sk_turma=f.sk_turma AND f.origem='UFS' AND f.chave_turma=o.chave_turma;

  INSERT INTO dw.turma_professor_adicional(sk_turma,sk_professor)
  SELECT DISTINCT f.sk_turma,v.sk_professor
  FROM tmp_ufs_vinculos v
  JOIN tmp_ufs_professor_referencia p USING(chave_turma)
  JOIN dw.fato_turmas f ON f.origem='UFS' AND f.chave_turma=v.chave_turma
  WHERE v.sk_professor<>p.sk_professor
  ON CONFLICT(sk_turma,sk_professor) DO NOTHING;
END;
$$;

COMMIT;
