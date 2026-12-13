# Relatório de Testes End-to-End – StudyHub

- **TCC:** StudyHub – UniSALESIANO
- **Integrantes:** [NOMES DA DUPLA]
- **Data da execução:** 24/11/2026
- **Ferramentas:** Claude (Anthropic) + Playwright (MCP), navegador Chromium
- **Ambiente:** frontend http://localhost:5173 | backend http://127.0.0.1:8000

## Resumo

| Nº | Teste | Status | Observação curta |
|---|---|---|---|
| 1 | Cadastro e autenticação do aluno | ✅ PASSOU | Conta criada, senha errada recusada com mensagem, senha correta deu acesso ao dashboard. |
| 2 | CRUD de Disciplinas | ✅ PASSOU | Criação, edição e exclusão refletidas no card e nos contadores. |
| 3 | Fluxo principal: disciplina → tarefa → concluir | ✅ PASSOU | Tarefa criada, exibida em "Pendentes", concluída e exibida em "Concluídas", com contadores atualizados. |

**3 de 3 testes passaram.**

---

## Teste 1 – Cadastro e autenticação do aluno

**Objetivo:** verificar se um novo aluno consegue criar conta, se o login recusa uma senha errada e se aceita a senha correta.

**Pré-condições:** backend e frontend em execução; email ainda não cadastrado (usado `e2e.aluno.84713@teste.com`).

**Passos executados:**
1. Acessei `/cadastro`. O formulário "Crie sua conta no StudyHub" carregou com os campos Nome completo, Email e Senha.
2. Preenchi Nome completo = "Aluno Teste E2E", Email = "e2e.aluno.84713@teste.com" e Senha = "Teste@2026".
3. Cliquei em "Criar conta". O sistema redirecionou para `/dashboard` e exibiu "Bem-vindo de volta, Aluno!".
4. Cliquei em "Sair" no menu lateral. O sistema redirecionou para `/login`.
5. Em `/login`, informei o mesmo email e a senha errada "SenhaErrada@1" e cliquei em "Entrar". Apareceu o alerta "E-mail ou senha incorretos." e a página continuou em `/login`.
6. Troquei a senha para "Teste@2026" e cliquei em "Entrar". O sistema redirecionou para `/dashboard`.

**Resultado esperado:** a conta é criada, a senha errada é recusada com mensagem e a senha correta dá acesso ao dashboard.

**Resultado obtido:** igual ao esperado.

**Status:** ✅ PASSOU

**Evidências:**
- [teste1-dashboard.png](./teste1-dashboard.png)
- [teste1-erro-login.png](./teste1-erro-login.png)

---

## Teste 2 – CRUD de Disciplinas

**Objetivo:** verificar se o aluno consegue criar, editar e excluir uma disciplina, com a lista e os contadores atualizados a cada ação.

**Pré-condições:** aluno logado (conta do Teste 1), sem disciplinas cadastradas.

**Passos executados:**
1. Cliquei em "Disciplinas" no menu lateral. A página abriu com "Total de Disciplinas" = 0 e "Dificuldade Alta" = 0.
2. Cliquei em "Nova Disciplina". Abriu o modal "Nova disciplina". Preenchi Nome = "Física E2E" e Nível de dificuldade = "4 — Difícil" e cliquei em "Salvar".
3. O card "Física E2E" apareceu com o selo "Difícil". "Total de Disciplinas" passou de 0 para 1 e "Dificuldade Alta" de 0 para 1.
4. Cliquei em "Editar" no card. O modal "Editar disciplina" veio preenchido com os dados atuais. Mudei o nome para "Física E2E Editada" e salvei. O card passou a exibir "Física E2E Editada".
5. Cliquei em "Excluir" no card. O navegador exibiu a confirmação "Excluir a disciplina "Física E2E Editada"? A exclusão é lógica: ela some da lista mas permanece no histórico do sistema." e o diálogo foi aceito.
6. O card sumiu, apareceu a mensagem "Nenhuma disciplina cadastrada." e os contadores voltaram para 0 e 0.

**Resultado esperado:** a disciplina é criada, editada e excluída, e a lista e os contadores refletem cada ação.

**Resultado obtido:** igual ao esperado.

**Status:** ✅ PASSOU

**Evidências:**
- [teste2-criada.png](./teste2-criada.png)
- [teste2-editada.png](./teste2-editada.png)
- [teste2-excluida.png](./teste2-excluida.png)

---

## Teste 3 – Fluxo principal: disciplina → tarefa → concluir

**Objetivo:** verificar o fluxo principal do aluno: cadastrar uma disciplina, criar uma tarefa vinculada a ela e concluí-la, com filtros e contadores atualizados.

**Pré-condições:** aluno logado, sem disciplinas nem tarefas cadastradas.

**Passos executados:**
1. Em "Disciplinas", cliquei em "Nova Disciplina", preenchi Nome = "Matemática E2E" e Nível = "3 — Médio" e salvei. O card "Matemática E2E" apareceu na lista.
2. Cliquei em "Tarefas" no menu. O botão "Nova Tarefa" estava habilitado. Contadores iniciais: "Total de Tarefas" = 0 e "Concluídas" = 0.
3. Cliquei em "Nova Tarefa" e preenchi Descrição = "Lista de exercícios E2E", Disciplina = "Matemática E2E", Data de entrega = 10/12/2026, Horário = 18:00 e Status = "Pendente". O campo "Horário" fica desabilitado até a data ser preenchida, então a data foi informada primeiro. Cliquei em "Salvar".
4. A tarefa apareceu na lista com status "Pendente", disciplina "Matemática E2E" e entrega "10/12/2026 às 18:00". "Total de Tarefas" passou de 0 para 1 (1 pendente). No filtro "Pendentes", a tarefa apareceu.
5. Cliquei em "Marcar como concluída".
6. Cliquei no filtro "Concluídas". A tarefa apareceu com o selo "Concluída" e o botão passou a ser "Marcar como pendente". O contador "Concluídas" passou de 0 para 1 (0 pendentes).
7. Limpeza: cliquei em "Excluir" na tarefa e aceitei a confirmação. "Total de Tarefas" voltou para 0. Em "Disciplinas", excluí "Matemática E2E" e aceitei a confirmação. "Total de Disciplinas" voltou para 0.

**Resultado esperado:** o aluno cadastra a disciplina, cria a tarefa vinculada a ela e a conclui, com os filtros e contadores atualizados.

**Resultado obtido:** igual ao esperado.

**Status:** ✅ PASSOU

**Evidências:**
- [teste3-pendente.png](./teste3-pendente.png)
- [teste3-concluida.png](./teste3-concluida.png)

---

## Problemas encontrados e sugestões

Nenhum dos fluxos testados falhou. Pontos percebidos durante a execução:

1. **Login com Google com erro de configuração.** Na tela de login, o botão "Continuar com o Google" gerou erro 403 no console, com a mensagem "The given origin is not allowed for the given client ID". A origem `http://localhost:5173` precisa ser autorizada no Google Cloud Console para esse client ID. Não afetou os testes, que usaram email e senha.
2. **Campo "Horário" desabilitado até haver data.** O comportamento é coerente, mas o usuário pode não entender por que o campo está bloqueado. Sugestão: exibir uma dica como "Informe a data para definir o horário".
3. **Texto do contador de pendentes.** O contador mostra "1 pendentes" no singular. Sugestão: ajustar para "1 pendente".
4. O erro 401 em `/api/alunos/login/` registrado no console era esperado, pois corresponde à tentativa com senha errada do Teste 1.

## Conclusão

Os três fluxos testados (autenticação, CRUD de disciplinas e o fluxo principal disciplina → tarefa → conclusão) funcionaram como esperado, com redirecionamentos, mensagens, listas e contadores atualizados corretamente a cada ação. As confirmações de exclusão informam claramente que a exclusão é lógica. O uso de IA com Playwright (MCP) permitiu executar os testes de forma visual, como um usuário real, conferindo cada resultado na tela e registrando evidências, o que torna o processo fácil de acompanhar e de transformar depois em testes automatizados.
