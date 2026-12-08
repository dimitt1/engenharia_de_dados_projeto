-- Execute este script conectado como administrador (postgres) no database do DW/universidade no RDS.
-- Substitua 'TROQUE_PELA_SENHA_FORTE_AQUI' pela senha escolhida antes de executar.

DO $$
BEGIN
  IF NOT EXISTS (SELECT 1 FROM pg_roles WHERE rolname = 'etl_user') THEN
    CREATE ROLE etl_user LOGIN PASSWORD 'peusucodemanga';
  END IF;
END
$$;

-- Permissão para conectar e criar/recriar o schema dw neste database
GRANT CONNECT, CREATE ON DATABASE universidade TO etl_user;

-- Caso o schema dw já exista, transfere a propriedade e concede acesso total ao usuário de ETL
DO $$
BEGIN
  IF EXISTS (SELECT 1 FROM information_schema.schemata WHERE schema_name = 'dw') THEN
    EXECUTE 'ALTER SCHEMA dw OWNER TO etl_user';
    EXECUTE 'GRANT ALL PRIVILEGES ON SCHEMA dw TO etl_user';
    EXECUTE 'GRANT ALL PRIVILEGES ON ALL TABLES IN SCHEMA dw TO etl_user';
    EXECUTE 'GRANT ALL PRIVILEGES ON ALL SEQUENCES IN SCHEMA dw TO etl_user';
    EXECUTE 'GRANT EXECUTE ON ALL FUNCTIONS IN SCHEMA dw TO etl_user';
  END IF;
END
$$;

ALTER DEFAULT PRIVILEGES IN SCHEMA dw
  GRANT ALL PRIVILEGES ON TABLES TO etl_user;
ALTER DEFAULT PRIVILEGES IN SCHEMA dw
  GRANT ALL PRIVILEGES ON SEQUENCES TO etl_user;
ALTER DEFAULT PRIVILEGES IN SCHEMA dw
  GRANT EXECUTE ON FUNCTIONS TO etl_user;

-- Permissão somente leitura na base relacional transacional (Parte 1)
DO $$
BEGIN
  IF EXISTS (SELECT 1 FROM information_schema.schemata WHERE schema_name = 'universidade') THEN
    EXECUTE 'GRANT USAGE ON SCHEMA universidade TO etl_user';
    EXECUTE 'GRANT SELECT ON ALL TABLES IN SCHEMA universidade TO etl_user';
  END IF;
END
$$;

ALTER DEFAULT PRIVILEGES IN SCHEMA universidade
  GRANT SELECT ON TABLES TO etl_user;
