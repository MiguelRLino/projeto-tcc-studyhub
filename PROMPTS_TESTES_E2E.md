# Prompts – Testes End-to-End do StudyHub com IA + Playwright

Use estes prompts, em ordem, numa ferramenta de IA com o **Playwright MCP** (Claude, Claude Code, Cursor etc.).
O navegador abre visível, então dá para gravar a tela durante a execução.

---

## 0. Antes de começar

1. **Suba o backend** (pasta `backend`):
   ```
   python manage.py runserver
   ```
   Fica em `http://127.0.0.1:8000`.
2. **Suba o frontend** (pasta `frontend`):
   ```
   npm run dev
   ```
   Fica em `http://localhost:5173`.
3. Abra `http://localhost:5173` no navegador e confirme que a landing page carrega.
4. Abra o gravador de tela (OBS ou Win+G) e **comece a gravar antes do Prompt 2**.

---

## Prompt 1 – Contexto e plano dos testes

```
Você vai atuar como engenheiro de QA e testar o StudyHub, sistema web do nosso TCC, usando o Playwright (MCP) de forma VISUAL, interagindo com a tela como um usuário real.

Sobre o sistema:
- StudyHub é uma plataforma de organização de estudos para alunos: disciplinas, tarefas, sessões de estudo, calendário, relatórios, caderno digital e assistente de IA.
- Frontend (React + Vite): http://localhost:5173
- Backend (Django + JWT): http://127.0.0.1:8000
- Rotas públicas: / (landing), /cadastro, /login, /esqueci-senha
- Rotas do aluno (exigem login): /dashboard, /disciplinas, /tarefas, /sessoes, /calendario, /relatorios, /cadernos, /assistente, /perfil
- Regras de senha do cadastro: mínimo 8 caracteres, 1 letra maiúscula, 1 número e 1 caractere especial.

Os 3 testes end-to-end são:

TESTE 1 – Cadastro e autenticação do aluno
  1. Acessar /cadastro.
  2. Preencher "Nome completo" = "Aluno Teste E2E", "Email" = "e2e.aluno.<numero-aleatorio>@teste.com" e "Senha" = "Teste@2026".
  3. Clicar em "Criar conta" e verificar o redirecionamento para /dashboard.
  4. Sair da conta pelo botão de sair do menu.
  5. Em /login, tentar entrar com o mesmo email e a senha errada "SenhaErrada@1". Verificar que aparece uma mensagem de erro e que continua na tela de login.
  6. Entrar com a senha correta, clicar em "Entrar" e verificar que voltou ao /dashboard.
  Resultado esperado: a conta é criada, a senha errada é recusada com mensagem e a senha correta dá acesso ao dashboard.

TESTE 2 – CRUD de Disciplinas
  1. No menu lateral, clicar em "Disciplinas".
  2. Clicar em "Nova Disciplina", preencher "Nome" = "Física E2E" e "Nível de dificuldade" = "4 — Difícil", e clicar em "Salvar".
  3. Verificar que o card "Física E2E" aparece na lista e que os contadores "Total de Disciplinas" e "Dificuldade Alta" aumentaram.
  4. Clicar em "Editar" no card, mudar o nome para "Física E2E Editada" e salvar. Verificar o novo nome na lista.
  5. Clicar em "Excluir" no card e ACEITAR o diálogo de confirmação do navegador (use browser_handle_dialog).
  6. Verificar que o card sumiu e que os contadores voltaram ao valor anterior.
  Resultado esperado: a disciplina é criada, editada e excluída, e a lista e os contadores refletem cada ação.

TESTE 3 – Fluxo principal: disciplina → tarefa → concluir
  1. Em "Disciplinas", criar a disciplina "Matemática E2E" com nível "3 — Médio".
  2. Ir em "Tarefas" e verificar que o botão "Nova Tarefa" está habilitado.
  3. Clicar em "Nova Tarefa" e preencher "Descrição" = "Lista de exercícios E2E", "Disciplina" = "Matemática E2E", "Data de entrega" = uma data futura (ex.: 10/12/2026), "Horário" = "18:00" e "Status" = "Pendente". Clicar em "Salvar".
  4. Verificar que a tarefa aparece na lista e no filtro "Pendentes", e que "Total de Tarefas" aumentou.
  5. Clicar no botão "Marcar como concluída" da tarefa.
  6. Clicar no filtro "Concluídas" e verificar que a tarefa aparece ali, e que o contador "Concluídas" aumentou.
  7. Limpeza: excluir a tarefa e depois a disciplina "Matemática E2E", aceitando as confirmações.
  Resultado esperado: o aluno cadastra a disciplina, cria a tarefa vinculada a ela e a conclui, com os filtros e contadores atualizados.

Agora:
1. Abra o navegador em http://localhost:5173 e confirme que o sistema está no ar.
2. Revise o plano acima, aponte se algum passo não bate com o que você vê na tela e ajuste se necessário.
3. NÃO execute os testes ainda. Espere eu dizer "pode executar".
```

---

## Prompt 2 – Execução visual (GRAVAR ESTA PARTE)

```
Pode executar. Rode os 3 testes, um de cada vez, usando o Playwright de forma visual no navegador aberto.

Regras:
- Antes de cada ação, escreva uma linha curta dizendo o que vai fazer (ex.: "Clicando em 'Nova Disciplina'"), para facilitar o acompanhamento na gravação.
- Interaja só pela interface, como um usuário. Não chame a API nem o banco diretamente.
- Depois de cada passo importante, confira na tela se o resultado aconteceu (redirecionamento, mensagem, card na lista, contador).
- Tire screenshots e salve em ./e2e-resultados/:
  teste1-dashboard.png, teste1-erro-login.png, teste2-criada.png, teste2-editada.png, teste2-excluida.png, teste3-pendente.png, teste3-concluida.png. Tire também um screenshot em qualquer erro.
- Para cada teste, anote: status (PASSOU / FALHOU), o que foi observado em cada passo e, se falhar, o erro exato e o passo em que falhou.
- Se algo falhar, NÃO altere o código do sistema. Só registre e siga para o próximo teste.
- Diálogos de confirmação (window.confirm) devem ser aceitos com browser_handle_dialog.

No final, mostre um resumo rápido: Teste 1, Teste 2 e Teste 3, cada um com PASSOU ou FALHOU.
```

---

## Prompt 3 – Gerar o .md de resultados

````
Agora gere o arquivo ./e2e-resultados/RESULTADO_TESTES_E2E.md, em português, com esta estrutura:

# Relatório de Testes End-to-End – StudyHub
- TCC: StudyHub – UniSALESIANO
- Integrantes: [NOMES DA DUPLA]
- Data da execução: (data de hoje)
- Ferramentas: [NOME DA FERRAMENTA DE IA] + Playwright (MCP), navegador Chromium
- Ambiente: frontend http://localhost:5173 | backend http://127.0.0.1:8000

## Resumo
Tabela: Nº | Teste | Status | Observação curta
Linha final: "X de 3 testes passaram."

## Teste 1 – Cadastro e autenticação do aluno
- Objetivo
- Pré-condições
- Passos executados (numerados, com o que realmente aconteceu em cada um)
- Resultado esperado
- Resultado obtido
- Status: ✅ PASSOU ou ❌ FALHOU
- Evidências: links para os screenshots

## Teste 2 – CRUD de Disciplinas
(mesma estrutura)

## Teste 3 – Fluxo principal: disciplina → tarefa → concluir
(mesma estrutura)

## Problemas encontrados e sugestões
Falhas, lentidão, mensagens confusas ou melhorias de usabilidade percebidas. Se não houver, diga isso.

## Conclusão
De 2 a 4 frases sobre a qualidade dos fluxos testados e sobre o uso de IA + Playwright para testes E2E.

Use somente o que realmente aconteceu na execução. Não invente resultados.
````

---

## Prompt 4 (opcional) – Transformar em testes automatizados

```
Com base nos 3 testes que você executou, crie testes Playwright em JavaScript em ./frontend/tests/e2e/ (teste1-autenticacao.spec.js, teste2-disciplinas.spec.js, teste3-tarefas.spec.js) e um playwright.config.js com baseURL http://localhost:5173.
Use seletores estáveis (getByRole, getByLabel, getByText), trate o window.confirm com page.on('dialog') e gere um email único a cada execução.
Depois rode "npx playwright test --headed" e me diga o resultado.
```

---

## Entrega no AVA (cada integrante)

1. `RESULTADO_TESTES_E2E.md`, gerado no Prompt 3.
2. `video.txt`, contendo só o link do vídeo. Suba o vídeo no YouTube como "Não listado" ou no Google Drive com "Qualquer pessoa com o link". Abra o link numa janela anônima para confirmar que está compartilhado.
