BEGIN;

CREATE TABLE IF NOT EXISTS dw.stg_rel_departamentos (
  cod_depto text,
  nome text
);

CREATE TABLE IF NOT EXISTS dw.stg_rel_usuarios (
  cpf text,
  nome text
);

CREATE TABLE IF NOT EXISTS dw.stg_rel_professores (
  mat_professor text,
  cpf text,
  departamento text,
  formacao text,
  tipo_jornada_trabalho text
);

CREATE TABLE IF NOT EXISTS dw.stg_rel_disciplinas (
  cod_disc text,
  nome text,
  creditos integer,
  depto_responsavel text
);

CREATE TABLE IF NOT EXISTS dw.stg_rel_semestres (
  ano integer,
  semestre integer
);

CREATE TABLE IF NOT EXISTS dw.stg_rel_turmas (
  id_turma integer,
  cod_disc text,
  numero integer,
  ano integer,
  semestre integer
);

CREATE TABLE IF NOT EXISTS dw.stg_rel_leciona (
  id_turma integer,
  mat_professor text
);

CREATE TABLE IF NOT EXISTS dw.stg_rel_cursa (
  id_turma integer,
  mat_estudante text,
  nota numeric
);

CREATE OR REPLACE FUNCTION dw.carregar_relacional() RETURNS void
LANGUAGE plpgsql
AS $$
BEGIN
  IF NOT EXISTS (SELECT 1 FROM dw.stg_rel_turmas) THEN
    RAISE EXCEPTION 'A carga Relacional (UNIVERSIDADE) exige dados em dw.stg_rel_turmas';
  END IF;

  -- 1. dim_departamento
  INSERT INTO dw.dim_departamento (sigla, nome)
  SELECT upper(trim(cod_depto)), min(trim(nome))
  FROM dw.stg_rel_departamentos
  WHERE nullif(trim(cod_depto), '') IS NOT NULL
    AND nullif(trim(nome), '') IS NOT NULL
  GROUP BY upper(trim(cod_depto))
  ON CONFLICT (sigla) DO UPDATE SET nome = EXCLUDED.nome;

  -- 2. dim_professor (cruza professores + usuarios via cpf)
  INSERT INTO dw.dim_professor (nome, sk_departamento_lotacao, formacao, tipo_jornada_trabalho)
  SELECT DISTINCT
         dw.normalizar_chave(u.nome),
         coalesce(dep.sk_departamento, 0),
         coalesce(nullif(dw.normalizar_chave(p.formacao), ''), 'NAO INFORMADO'),
         CASE upper(trim(p.tipo_jornada_trabalho))
           WHEN '20H' THEN '20H'
           WHEN '40H' THEN '40H'
           WHEN 'DE'  THEN 'DE'
           ELSE NULL
         END
  FROM dw.stg_rel_professores p
  JOIN dw.stg_rel_usuarios u ON trim(u.cpf) = trim(p.cpf)
  LEFT JOIN dw.dim_departamento dep ON dep.sigla = upper(trim(p.departamento))
  WHERE nullif(trim(u.nome), '') IS NOT NULL
    AND dw.normalizar_chave(u.nome) <> 'NAO INFORMADO'
  ON CONFLICT (nome, sk_departamento_lotacao, formacao) DO UPDATE
    SET tipo_jornada_trabalho = coalesce(
          EXCLUDED.tipo_jornada_trabalho,
          dw.dim_professor.tipo_jornada_trabalho
        );

  -- 3. dim_disciplina
  INSERT INTO dw.dim_disciplina (codigo, nome, sk_departamento, cr_total)
  SELECT upper(trim(d.cod_disc)),
         min(trim(d.nome)),
         coalesce(min(dep.sk_departamento), 0),
         min(d.creditos)
  FROM dw.stg_rel_disciplinas d
  LEFT JOIN dw.dim_departamento dep ON dep.sigla = upper(trim(d.depto_responsavel))
  WHERE nullif(trim(d.cod_disc), '') IS NOT NULL
    AND nullif(trim(d.nome), '') IS NOT NULL
    AND dw.normalizar_chave(d.cod_disc) <> 'NAO INFORMADO'
  GROUP BY upper(trim(d.cod_disc))
  ON CONFLICT (codigo) DO UPDATE SET
    nome = coalesce(nullif(EXCLUDED.nome, ''), dw.dim_disciplina.nome),
    sk_departamento = CASE
      WHEN EXCLUDED.sk_departamento <> 0 THEN EXCLUDED.sk_departamento
      ELSE dw.dim_disciplina.sk_departamento
    END,
    cr_total = coalesce(EXCLUDED.cr_total, dw.dim_disciplina.cr_total);

  -- 4. dim_semestre (inclui semestres cadastrados e os referenciados em turmas)
  INSERT INTO dw.dim_semestre (ano, periodo)
  SELECT DISTINCT ano, semestre
  FROM (
    SELECT ano, semestre FROM dw.stg_rel_semestres
    UNION
    SELECT ano, semestre FROM dw.stg_rel_turmas
  ) s
  WHERE ano > 0 AND semestre >= 0
  ON CONFLICT (ano, periodo) DO NOTHING;

  -- Mapeamento auxiliar: mat_professor -> sk_professor
  DROP TABLE IF EXISTS pg_temp.tmp_rel_prof_sk;
  CREATE TEMP TABLE tmp_rel_prof_sk ON COMMIT DROP AS
  SELECT trim(p.mat_professor) AS mat_professor,
         coalesce(dp.sk_professor, 0) AS sk_professor
  FROM dw.stg_rel_professores p
  LEFT JOIN dw.stg_rel_usuarios u ON trim(u.cpf) = trim(p.cpf)
  LEFT JOIN dw.dim_departamento dep ON dep.sigla = upper(trim(p.departamento))
  LEFT JOIN dw.dim_professor dp
    ON dp.nome = dw.normalizar_chave(u.nome)
   AND dp.sk_departamento_lotacao = coalesce(dep.sk_departamento, 0)
   AND dp.formacao = coalesce(nullif(dw.normalizar_chave(p.formacao), ''), 'NAO INFORMADO');

  -- Vínculos turma -> sk_professor
  DROP TABLE IF EXISTS pg_temp.tmp_rel_vinculos;
  CREATE TEMP TABLE tmp_rel_vinculos ON COMMIT DROP AS
  SELECT DISTINCT l.id_turma, coalesce(rp.sk_professor, 0) AS sk_professor
  FROM dw.stg_rel_leciona l
  LEFT JOIN tmp_rel_prof_sk rp ON rp.mat_professor = trim(l.mat_professor);

  -- Professor de referência da fato (menor sk diferente de 0, ou 0 se não houver)
  DROP TABLE IF EXISTS pg_temp.tmp_rel_prof_ref;
  CREATE TEMP TABLE tmp_rel_prof_ref ON COMMIT DROP AS
  SELECT t.id_turma,
         coalesce(min(v.sk_professor) FILTER (WHERE v.sk_professor <> 0), 0) AS sk_professor
  FROM dw.stg_rel_turmas t
  LEFT JOIN tmp_rel_vinculos v ON v.id_turma = t.id_turma
  GROUP BY t.id_turma;

  -- Métricas de cursa por turma (nota >= 5 aprova; se nenhuma nota lançada, métricas vão NULL)
  DROP TABLE IF EXISTS pg_temp.tmp_rel_metricas;
  CREATE TEMP TABLE tmp_rel_metricas ON COMMIT DROP AS
  SELECT id_turma,
         count(*)::integer AS num_matriculados,
         CASE WHEN count(nota) > 0 THEN round(avg(nota)::numeric, 2) ELSE NULL END AS media_notas,
         CASE WHEN count(nota) > 0 THEN count(*) FILTER (WHERE nota >= 5)::integer ELSE NULL END AS num_aprovados,
         CASE WHEN count(nota) > 0 THEN count(*) FILTER (WHERE nota < 5)::integer ELSE NULL END AS num_reprovados
  FROM dw.stg_rel_cursa
  GROUP BY id_turma;

  -- Remove da fato turmas de origem UNIVERSIDADE que foram deletadas na origem (CRUD)
  DELETE FROM dw.fato_turmas f
  WHERE f.origem = 'UNIVERSIDADE'
    AND NOT EXISTS (
      SELECT 1 FROM dw.stg_rel_turmas t
      WHERE t.id_turma::text = f.chave_turma
    );

  -- 5. fato_turmas
  INSERT INTO dw.fato_turmas (
    origem, chave_turma, sk_professor, sk_disciplina, sk_departamento, sk_semestre,
    num_matriculados, media_notas, num_aprovados, num_reprovados
  )
  SELECT 'UNIVERSIDADE',
         t.id_turma::text,
         pr.sk_professor,
         coalesce(d.sk_disciplina, 0),
         coalesce(d.sk_departamento, 0),
         coalesce(s.sk_semestre, 0),
         coalesce(m.num_matriculados, 0),
         m.media_notas,
         m.num_aprovados,
         m.num_reprovados
  FROM dw.stg_rel_turmas t
  JOIN tmp_rel_prof_ref pr ON pr.id_turma = t.id_turma
  LEFT JOIN dw.dim_disciplina d ON d.codigo = upper(trim(t.cod_disc))
  LEFT JOIN dw.dim_semestre s ON s.ano = t.ano AND s.periodo = t.semestre
  LEFT JOIN tmp_rel_metricas m ON m.id_turma = t.id_turma
  ON CONFLICT (origem, chave_turma) DO UPDATE SET
    sk_professor = EXCLUDED.sk_professor,
    sk_disciplina = EXCLUDED.sk_disciplina,
    sk_departamento = EXCLUDED.sk_departamento,
    sk_semestre = EXCLUDED.sk_semestre,
    num_matriculados = EXCLUDED.num_matriculados,
    media_notas = EXCLUDED.media_notas,
    num_aprovados = EXCLUDED.num_aprovados,
    num_reprovados = EXCLUDED.num_reprovados;

  -- 6. turma_professor_adicional (quando uma turma tem mais de 1 docente)
  DELETE FROM dw.turma_professor_adicional a
  USING dw.fato_turmas f
  WHERE a.sk_turma = f.sk_turma
    AND f.origem = 'UNIVERSIDADE';

  INSERT INTO dw.turma_professor_adicional (sk_turma, sk_professor)
  SELECT DISTINCT f.sk_turma, v.sk_professor
  FROM tmp_rel_vinculos v
  JOIN tmp_rel_prof_ref pr ON pr.id_turma = v.id_turma
  JOIN dw.fato_turmas f ON f.origem = 'UNIVERSIDADE' AND f.chave_turma = v.id_turma::text
  WHERE v.sk_professor <> pr.sk_professor
  ON CONFLICT (sk_turma, sk_professor) DO NOTHING;
END;
$$;

COMMIT;
