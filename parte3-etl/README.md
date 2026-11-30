# Esquema estrela de turmas

O arquivo `esquema_estrela.sql` cria o esquema `dw` em um banco PostgreSQL com
encoding UTF-8. Executar uma vez, com permissão de criação de esquema. O script
abre uma transação e preserva um esquema `dw` preexistente em caso de conflito.

## CSVs do grupo Ensino

Os dez arquivos versionados em `${PROJECT_HOME}/csvs/` usam UTF-8 sem BOM,
vírgula e cabeçalho. Usar aspas duplas como delimitador de texto e aceitar
campos com quebras de linha. As contagens abaixo são de registros lógicos.
Fonte: [Portal de Dados Abertos da UFS](https://dados.ufs.br/group/ensino).

| Arquivo | Registros | Campos utilizados |
| --- | ---: | --- |
| Unidades acadêmicas | 232 | `sigla`, `nome` |
| Componentes curriculares | 20.125 | `nivel`, `codigo`, `nome`, `departamento`, `cr_total` |
| Docentes | 1.810 | `nome`, `lotacao`, `formacao`, `tipo_jornada_trabalho` |
| Turmas de 2020 a 2026 | 81.253 | `ano`, `periodo`, `codigo_componente`, `componente_curricular`, `codigo_turma`, `campus_turma`, `situacao_turma`, `docentes`, `matriculados`; `data_inicio` e `descricao_horario` nos empates abaixo |

Os sete CSVs de turmas têm o mesmo cabeçalho e os anos correspondem aos
arquivos. Não há linhas integralmente repetidas nos quatro conjuntos.
`ano`, `periodo`, `matriculados` e `cr_total` contêm inteiros. Os períodos
observados vão de 0 a 4. As matrículas vão de 0 a 197, sem campos vazios.
Há 168 ofertas sem docente e 22.293 com o literal `NÃO INFORMADO` no campus
(contagem após normalização). Os CSVs de turmas não contêm notas.

### Seleção das ofertas de graduação

1. Selecionar componentes com `nivel = 'G'`. Há 520 códigos repetidos no
   catálogo completo e nenhum nos 13.002 componentes de graduação. Preservar
   os 12 componentes de graduação com zero crédito; se vier vazio, usar `NULL`.
2. Classificar a oferta pelo código no **catálogo completo**. Se o código
   atender a mais de um nível, comparar também `componente_curricular` com
   `nome` normalizado. Aceitar quando só a graduação corresponder. Separar
   os casos sem classificação para conferência, sem inferir nível pelo prefixo.
3. Adotar `CONSOLIDADA` e `ABERTA` conforme a recomendação do guia. Com essas
   situações, 72.237 ofertas são de graduação, 7.761 são de outros níveis e
   60 não têm código no catálogo. Cruzar só com o catálogo de graduação
   incluiria indevidamente 229 ofertas de outro nível.

## Contrato das dimensões

As SKs são inteiras, geradas pelo banco. No Hop, fazer lookup ou Insert/Update
pelas chaves abaixo e recuperar a SK. Reservar a linha 0 de cada dimensão para
referência ausente. Atributos descritivos são atualizados na mesma SK (tipo 1).
Usar as variáveis de conexão previstas em `.env.example` e definir
`${PROJECT_HOME}` como a pasta `parte3-etl`.

| Dimensão | Chave de lookup | Regra |
| --- | --- | --- |
| `dim_departamento` | `sigla` | `UPPER(TRIM())` de `cod_depto` ou `sigla`. Há 232 siglas únicas. O nome pode se repetir e `sigla_academica` tem espaços finais em 229 registros. |
| `dim_professor` | `nome, sk_departamento_lotacao, formacao` | Nome e formação em maiúsculas, sem espaços nas extremidades e sem acentos, como em `dw.normalizar_chave`. Usar `NAO INFORMADO` para formação ausente; `SEM TITULACAO` é um valor declarado. Jornada aceita `20H`, `40H`, `DE` ou `NULL`: mapear as duas cargas horárias por extenso e `DEDICAÇÃO EXCLUSIVA` antes da gravação. |
| `dim_disciplina` | `codigo` | `UPPER(TRIM())` de `cod_disc` ou `codigo`. O departamento do CSV já é uma sigla. A sigla `CAA` de 96 componentes de graduação não consta em Unidades. Procurar no cadastro consolidado; usar SK 0 se continuar sem correspondência, como em `COMP0298` no dump. |
| `dim_semestre` | `ano, periodo` | Converter em inteiros. O período zero da UFS é válido. A sentinela tem ano e período zero. O recorte 2020–2026 vale apenas para os CSVs de turmas. |

Para resolver `lotacao`, comparar o nome normalizado da unidade antes de
obter a sigla. Há 1.277 docentes com correspondência única, 531 com duas
siglas candidatas e 2 sem correspondência no CSV de unidades. Usar SK de
departamento 0 enquanto faltar evidência de qual unidade é a correta.
Nos dados da universidade, usar a sigla de origem mesmo quando o nome divergir
ou estiver associado a mais de uma sigla.

O SIAPE mascarado tem apenas 296 valores distintos. Para a universidade,
seguir `leciona.mat_professor → professor → usuario` e resolver a chave composta.
Para a UFS, separar `docentes` por vírgula, aplicar trim e comparar cada nome
com o **cadastro de docentes da UFS**, que tem 1.810 nomes normalizados distintos.
Recuperar a SK pela chave composta desse cadastro. Em 12.036 das 72.237
ofertas selecionadas, pelo menos um nome da lista não consta no cadastro.
Representar nomes ausentes ou sem correspondência com a SK 0, preservando
os vínculos que puderem ser identificados na mesma oferta.

## Granularidade e vínculo docente

Cada linha de `dw.fato_turmas` representa **uma oferta de turma**. A chave de
recarga é `(origem, chave_turma)`. Na universidade, usar `UNIVERSIDADE` e
`id_turma` em texto decimal. O documento Mongo que reproduz a mesma turma
usa a mesma chave. Usar `MONGODB` para oferta independente criada nessa fonte;
uma coincidência numérica entre cadastros independentes não prova identidade.

Para `UFS`, concatenar ano, período, código do componente, código da turma e
campus, nessa ordem, com `|`. Normalizar os textos com `dw.normalizar_chave`;
preservar zeros e letras de `codigo_turma`. O literal de campus desconhecido
fica `NAO INFORMADO`. Os campos desta chave não contêm `|` nos arquivos.
Conferir esse delimitador e a unicidade antes de cada carga. Há três pares
com a mesma chave base. Aplicar os sufixos abaixo em toda recarga dessas
ofertas, mesmo ao processar um único registro.

| Semestre | Componente e turma | Campus | Sufixo após `|` |
| --- | --- | --- | --- |
| 2020.1 | EDSAU0012, TURMA 01 | Campus Universitário Prof. Antônio Garcia Filho | Data inicial em ISO: `2021-03-10` ou `2021-03-12` |
| 2020.1 | EDSAU0019, TURMA 01 | Campus Universitário Prof. Antônio Garcia Filho | Data inicial em ISO: `2020-10-19` ou `2021-03-17` |
| 2021.1 | QUI0068, TURMA 05 | Fundação Universidade Federal de Sergipe | Horário: `4T3456` ou `6M3456` |

O portal não traz ID estável de oferta nessa extração. Se houver nova colisão
ou retificação de um discriminador, reconciliar a chave antes do upsert.
Não usar docente, quantidade de matrículas ou posição da linha para identificar
uma turma. O departamento da fato é o responsável pela disciplina.

Gravar a menor SK de professor **conhecida** em `fato_turmas.sk_professor`
(0 se nenhuma for conhecida). É uma referência técnica, sem atribuição de
titularidade. Gravar as demais SKs distintas em `turma_professor_adicional`,
inclusive 0 se houver um nome não resolvido junto a docentes identificados.
Na recarga, reconciliar o conjunto de vínculos da oferta na mesma transação
da fato, retirando vínculos antigos. A visão `dw.turma_professor` reúne todos
os vínculos. Para totalizar matrículas das turmas de um grupo de professores,
filtrar a fato com `EXISTS` sobre essa visão: uma turma compartilhada
contribui uma vez. Totais individuais de docentes que compartilham turmas
não são aditivos entre si.

No CSV, copiar `matriculados` e manter as três métricas de avaliação em `NULL`.
Na universidade, agregar `cursa` por turma antes de associar docentes: contar
as matrículas, calcular `AVG(nota)` e contar notas ≥ 5 e < 5. Se
`COUNT(nota) = 0`, deixar média, aprovados e reprovados em `NULL`. Uma turma
sem linhas em `cursa` tem zero matrículas; uma quantidade desconhecida na
origem permanece `NULL`. Para médias globais, ponderar cada média de turma
pelo número de notas disponíveis (`num_aprovados + num_reprovados`).

Na futura carga, preservar as sentinelas, resolver departamentos na ordem
PostgreSQL → MongoDB → UFS, depois professores, disciplinas e semestres, e só
então as ofertas e seus vínculos (mesma precedência de fontes). Ao reencontrar
a mesma entidade, preservar atributos conhecidos se a outra fonte vier vazia.
