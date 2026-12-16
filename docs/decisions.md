# Decisões Arquiteturais e de Segurança (ADRs)

Este documento registra, em formato de **ADR (Architecture Decision Records)**, as principais escolhas técnicas, alternativas descartadas, *trade-offs* e mitigações de segurança do projeto **Financial Assistant**.

> **Regra deste arquivo:** aqui entram **apenas decisões já aplicadas no código**. Decisões futuras (como banco de dados, ETL/OCR e agentes) serão adicionadas conforme cada etapa for concluída.

---

## Sumário das Decisões

| ID | Título | Camada | Status |
| :--- | :--- | :--- | :--- |
| **ADR-001** | Arquitetura Hexagonal (Ports & Adapters) | Geral | Implementado |
| **ADR-002** | Stack de Ferramentas (`uv`, `ruff`, `pytest`) | Tooling | Implementado |
| **ADR-003** | Padrão de Imports (Relativos vs. Absolutos) | Convenção | Implementado |
| **ADR-004** | Value Objects Imutáveis (`DateRange`, `Money`) | Domínio | Implementado |
| **ADR-005** | Uso de `UUID` como Identificador | Domínio / Ports | Implementado |
| **ADR-006** | Contratos de Repositório com `typing.Protocol` | Ports | Implementado |
| **ADR-007** | Isolamento Multi-tenant Obrigatório (`user_id`) | Ports / Segurança | Implementado |
| **ADR-008** | Filtros Opcionais com Union Types (`\| None = None`) | Ports | Implementado |
| **ADR-009** | Ausência de Dados (`None`) e Separação de Exceções | Ports / Domínio | Implementado |
| **ADR-010** | Operação em Lote (`save_many`) em Transações | Ports | Implementado |

---

## ADR-001: Arquitetura Hexagonal (Ports & Adapters)
* **Status:** Implementado
* **Contexto:** Projetos financeiros tendem a acumular regras de negócio críticas (cálculos, datas, consistência de contas). Misturar essas regras com queries SQL, frameworks web ou bibliotecas externas dificulta testes, manutenção e troca de tecnologias.
* **Decisão:** Organizar o pacote `src/financial_assistant/` separando responsabilidades em camadas com direção de dependência apontando para o centro:
  * `domain/`: regras de negócio puras, entidades, *value objects* e exceções de domínio. Sem I/O, sem banco de dados e sem dependências externas.
  * `application/ports/`: contratos (interfaces) que definem o que a aplicação precisa do mundo externo (ex: `repositories.py`).
  * `infrastructure/` *(próxima etapa)*: implementações concretas (*adapters*) dos contratos.
* **Por quê:** Permite testar toda a lógica de negócio em memória em milissegundos, garante que o banco de dados seja apenas um detalhe substituível e isola a complexidade externa.
* **Alternativas descartadas:** Arquitetura em camadas tradicional fortemente acoplada a ORM/framework ou script monolítico (`app.py`), que misturam validação de domínio com persistência.
* **Segurança e Trade-offs:**
  * *Segurança:* reduz drasticamente a superfície de ataque no núcleo da aplicação, pois `domain/` não executa I/O, rede nem SQL.
  * *Trade-off:* gera mais *boilerplate* inicial (mais pastas, arquivos e interfaces) do que um CRUD simples, mas paga o custo conforme o projeto cresce.

---

## ADR-002: Stack de Ferramentas (`uv`, `ruff`, `pytest`)
* **Status:** Implementado
* **Contexto:** Era necessário padronizar o gerenciamento de dependências, estilo de código e execução de testes desde o início do repositório.
* **Decisão:** Adotar `uv` para gerenciamento de pacotes/ambiente virtual, `ruff` para linting e formatação (`ruff format` e `ruff check`) e `pytest` para testes unitários.
* **Por quê:** `uv` e `ruff` oferecem execução muito rápida e consolidam ferramentas que antes ficavam espalhadas (`pip`, `venv`, `black`, `isort`, `flake8`). O `pytest` mantém os testes enxutos e legíveis.
* **Alternativas descartadas:** `pip` + `requirements.txt` manual + múltiplas ferramentas de lint separadas.
* **Segurança e Trade-offs:**
  * *Segurança/Qualidade:* ajuda a capturar erros de sintaxe, imports não utilizados/fora de ordem e inconsistências de formatação antes que cheguem ao repositório.
  * *Trade-off:* exige disciplina para rodar o checkpoint (`ruff format`, `ruff check`, `pytest`) antes de cada commit.

---

## ADR-003: Padrão de Imports (Relativos vs. Absolutos)
* **Status:** Implementado
* **Contexto:** Durante o desenvolvimento de `domain/value_objects/date_range.py`, surgiu a dúvida entre usar imports absolutos ou manter os imports relativos já usados em `money.py`.
* **Decisão:** Priorizar a **consistência dentro de cada módulo/pacote**:
  * Dentro de subpacotes internos do domínio (ex: `domain/value_objects/`), manter **imports relativos** para módulos próximos (ex: `from ..exceptions import InvalidDateRangeError`).
  * Em arquivos fora de `src/` (como `tests/unit/...`) e em camadas que cruzam fronteiras do pacote (como `application/ports/repositories.py`), usar **imports absolutos** (ex: `from financial_assistant.domain...`).
  * Sempre manter imports da biblioteca padrão (`dataclasses`, `datetime`, `typing`, `uuid`) agrupados acima dos imports locais.
* **Por quê:** Misturar estilos na mesma pasta prejudica a leitura. Imports relativos entre arquivos fortemente acoplados facilitam uma eventual renomeação do pacote raiz; já em `tests/`, o import absoluto é necessário porque a pasta fica fora de `src/financial_assistant/`.
* **Alternativas descartadas:** Forçar 100% de imports absolutos ou 100% de imports relativos sem considerar a fronteira de `tests/`.
* **Segurança e Trade-offs:** Não tem impacto direto de segurança; o *trade-off* é apenas manter atenção visual (apoiado pelo `ruff`) para não misturar padrões dentro do mesmo diretório.

---

## ADR-004: Value Objects Imutáveis (`DateRange`, `Money`)
* **Status:** Implementado
* **Contexto:** Intervalos de datas e valores monetários precisam obedecer a regras rígidas o tempo todo (invariantes). Se um intervalo inválido ou um valor impreciso circular pelo sistema, gera bugs silenciosos difíceis de rastrear.
* **Decisão:** Modelar *Value Objects* com `@dataclass(frozen=True)` e validar invariantes dentro de `__post_init__(self) -> None`:
  * **`DateRange` (`domain/value_objects/date_range.py`):** armazena `start_date: date` e `end_date: date`. Lança `InvalidDateRangeError` se `start_date > end_date`. Expõe `contains(target_date: date) -> bool` com limites inclusivos (`start_date <= target_date <= end_date`).
  * **`Money` (`domain/value_objects/money.py`):** utiliza `Decimal` em vez de `float` para valores monetários e valida compatibilidade de moeda.
* **Por quê:** Segue o princípio de tornar estados inválidos irrepresentáveis. O uso de `frozen=True` impede alterações acidentais após a criação, e `Decimal` elimina erros clássicos de arredondamento de ponto flutuante (ex: `0.1 + 0.2 != 0.3`).
* **Alternativas descartadas:** Passar tuplas/datas soltas, validar datas apenas na API/UI, usar `float` para dinheiro ou dataclasses mutáveis.
* **Segurança e Trade-offs:**
  * *Segurança:* previne *logic bugs* financeiros, manipulação acidental de estado compartilhado e desvios de centavos em cálculos acumulados.
  * *Trade-off:* exige converter explicitamente dados primitivos vindos de bancos ou APIs para os objetos de domínio nas fronteiras da aplicação.

---

## ADR-005: Uso de `UUID` como Identificador
* **Status:** Implementado
* **Contexto:** Entidades principais (`Account`, `Category`, `Transaction`) e referências a usuários (`user_id`) precisam de identificadores únicos.
* **Decisão:** Tipar todos os IDs nos contratos e entidades como `uuid.UUID`.
* **Por quê:** Desacopla a geração de IDs do `AUTO_INCREMENT` do banco de dados (facilitando testes em memória e criação de entidades antes da persistência) e evita IDs sequenciais previsíveis (`1, 2, 3...`).
* **Alternativas descartadas:** Inteiros sequenciais (`int`).
* **Segurança e Trade-offs:**
  * *Segurança:* dificulta ataques triviais de enumeração de registros (ex: testar `/transactions/1`, `/transactions/2`). *Nota:* não substitui controle de acesso real (veja ADR-007).
  * *Trade-off:* UUIDs ocupam um pouco mais de espaço e são menos legíveis para humanos durante depuração manual do que inteiros curtos.

---

## ADR-006: Contratos de Repositório com `typing.Protocol`
* **Status:** Implementado
* **Contexto:** Em `application/ports/repositories.py`, era necessário definir os contratos de `AccountRepository`, `CategoryRepository` e `TransactionRepository` sem acoplar a camada de aplicação a nenhum banco de dados.
* **Decisão:** Utilizar `typing.Protocol` com assinaturas de métodos usando corpo `...` e **sem método `__init__`**.
* **Por quê:** Um *Port* não guarda estado (não possui conexão de banco nem dicionários em memória) e não deve ser instanciado diretamente — ele serve apenas como contrato/checklist. O `Protocol` habilita *structural subtyping* (tipagem estrutural): qualquer *adapter* futuro que implementar esses métodos com as mesmas assinaturas cumpre o contrato automaticamente, sem precisar herdar explicitamente da classe. O `__init__` fica restrito aos *adapters* concretos (onde conexões ou estruturas em memória são injetadas).
* **Alternativas descartadas:** `abc.ABC` com `@abstractmethod` (exige herança explícita e acopla levemente a hierarquia de classes).
* **Segurança e Trade-offs:**
  * *Qualidade:* verificadores de tipos estáticos (como Pyright/Mypy) acusam antes da execução se um *adapter* esquecer um método ou errar um parâmetro (como omitir `user_id`).
  * *Trade-off:* o Python não bloqueia a instanciação de uma classe incompleta em tempo de execução por padrão com `Protocol`; a garantia depende de rodar checagem estática de tipos e testes.

---

## ADR-007: Isolamento Multi-tenant Obrigatório (`user_id`)
* **Status:** Implementado
* **Contexto:** O sistema atenderá múltiplos usuários. Um usuário jamais pode visualizar ou acessar contas, categorias ou transações pertencentes a outro.
* **Decisão:** Tornar `user_id: UUID` um parâmetro **obrigatório** (sem valor padrão e sem `| None`) em todas as operações de leitura (`get_by_id` e `list_by_user`) dos três repositórios (`AccountRepository`, `CategoryRepository` e `TransactionRepository`).
* **Por quê:** Garante no próprio contrato da aplicação que nenhum caso de uso, serviço ou agente futuro consiga consultar um registro sem declarar explicitamente de qual usuário ele é.
* **Alternativas descartadas:** `get_by_id(account_id: UUID)` recebendo apenas o ID do recurso e deixando a verificação de dono para depois (fácil de esquecer).
* **Segurança e Trade-offs:**
  * *Segurança:* defesa estrutural contra **IDOR (Insecure Direct Object Reference) / Broken Access Control**. Mesmo que um atacante descubra o UUID de uma transação de outra pessoa, a consulta é obrigada a filtrar pelo `user_id` do solicitante.
  * *Trade-off:* aumenta levemente a verbosidade das chamadas e exige que os futuros *adapters* SQL realmente propaguem esse `user_id` nas cláusulas `WHERE`.

---

## ADR-008: Filtros Opcionais com Union Types (`| None = None`)
* **Status:** Implementado
* **Contexto:** Na listagem de transações (`TransactionRepository.list_by_user`), o usuário poderá buscar tudo ou combinar filtros diferentes (período, conta e/ou categoria).
* **Decisão:** Centralizar em um único método com parâmetros opcionais usando a sintaxe moderna de união de tipos do Python 3.10+ (`| None = None`):
  * `date_range: DateRange | None = None`
  * `account_id: UUID | None = None`
  * `category_id: UUID | None = None`
* **Por quê:** Evita explosão de métodos no repositório (ex: `list_by_user_and_date`, `list_by_user_and_account`, `list_by_user_date_and_category`). Cada parâmetro declara duas coisas: o tipo aceito (`Tipo` ou `None`) e o valor padrão (`None`), permitindo omiti-lo na chamada.
* **Alternativas descartadas:** Criar um método separado para cada combinação de filtro ou usar a sintaxe legada `typing.Optional[...]`.
* **Segurança e Trade-offs:**
  * *Trade-off:* simplifica muito a interface para quem consome o repositório, mas exige construção condicional de filtros (ex: adicionar cláusulas `AND` dinamicamente com queries parametrizadas) quando os *adapters* SQL forem implementados.

---

## ADR-009: Ausência de Dados (`None`) e Separação de Exceções
* **Status:** Implementado
* **Contexto:** Ao criar `repositories.py`, surgiu a dúvida se deveríamos criar novas exceções específicas para erros de repositório ou registro não encontrado.
* **Decisão:** Não criar exceções de repositório neste momento. Os métodos `get_by_id` retornam `Entidade | None` (ex: `Account | None`) quando o registro não existe. Exceções de regra de negócio (como `InvalidDateRangeError`) permanecem isoladas em `domain/exceptions.py`.
* **Por quê:** Não encontrar um registro nem sempre é um erro técnico de persistência — quem decide o significado disso é a camada de **Aplicação / Caso de Uso** (ex: lançar uma exceção de aplicação, retornar HTTP 404 ou criar um recurso padrão). Erros de infraestrutura (queda de conexão, violação de *constraint*) pertencem à camada de `infrastructure/` e só devem ser abstraídos em `application/exceptions.py` quando forem realmente necessários.
* **Alternativas descartadas:** Levantar `AccountNotFoundError` direto no `Protocol` do repositório ou misturar erros de banco dentro de `domain/exceptions.py`.
* **Segurança e Trade-offs:**
  * *Qualidade:* mantém o domínio limpo e o contrato dos repositórios simples.
  * *Trade-off:* quem chama `get_by_id` precisa sempre tratar explicitamente o caso `if entity is None:`.

---

## ADR-010: Operação em Lote (`save_many`) em Transações
* **Status:** Implementado
* **Contexto:** Diferente de contas e categorias (criadas uma a uma com baixa frequência), transações costumam entrar em volume quando extratos bancários são importados ou populados.
* **Decisão:** Incluir `save_many(self, transactions: list[Transaction]) -> None` no contrato do `TransactionRepository`, além do `save` individual.
* **Por quê:** Prepara o contrato para que futuros *adapters* otimizem inserções em massa (ex: *bulk insert* em uma única transação de banco), evitando chamar `save` dentro de um laço com dezenas ou centenas de idas e vindas ao banco.
* **Alternativas descartadas:** Expor apenas `save` individual e depender de loops na camada de aplicação.
* **Segurança e Trade-offs:**
  * *Consistência:* facilita futura inserção atômica ("salva o lote todo ou não salva nada").
  * *Trade-off:* adiciona um método extra para implementar em cada *adapter* de `TransactionRepository` (inclusive nos *adapters* em memória usados em testes).