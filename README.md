# DANV — Agentes de vendas e produção para o mercado angolano

Sistema de agentes autónomos que procuram clientes, criam serviços, negociam,
produzem o trabalho e fecham vendas no **WhatsApp**, no **Facebook Messenger** e
por **email (Gmail ou outro)** — cada resposta sai pela escrita certa do canal do
cliente (curta no WhatsApp, formal no email). Construído com o
[Mistral Agents SDK](https://docs.mistral.ai/studio/agents/getting-started/quickstart)
(`mistralai-agents`, modelo com raciocínio em modo alto).

## O que os agentes fazem sozinhos

- **Procuram clientes sem limite de fonte, em tempo real** — empresas de qualquer
  setor e particulares, em toda a internet: `pesquisar_pedidos` encontra quem está
  a **pedir** exatamente esse serviço agora (LinkedIn, Facebook, TikTok,
  Instagram, YouTube, fóruns, classificados), e `pesquisar_web` + `ver_pagina`
  analisam negócios sem website, sem presença digital ou desatualizados.
- **Criam o serviço** — analisam a necessidade e, se não existir no catálogo,
  registam um **serviço sob medida** com preço fundamentado
  (`registar_servico_sob_medida`); o desconto de **3%** é sempre automático.
- **Produzem o trabalho** — textos, conteúdo, código, HTML/CSS, planos
  (`registar_entrega` + `guardar_ficheiro_entrega`).
- **Negociam para não perder o cliente** — descoberta → valor → preço → objeções →
  fecho. Cliente que diz que não: o agente descobre o motivo, responde à objeção e
  oferece alternativa (menor âmbito, outra data, outro serviço). Máximo 2
  follow-ups por recusa — quem pressiona mais, perde o cliente e arrisca bloqueio.
- **Fazem alterações** — registam o pedido, refazem os ficheiros afetados sem
  estragar o resto, mostram nova prévia.
- **Atendem vários serviços do mesmo cliente** — cada serviço novo é uma nova
  entrega, com o seu próprio pagamento.
- **Trabalham em equipa, com especialistas** — o Negociador comanda dois
  subagentes: o **danv-prospektor** (caça de clientes em paralelo, devolve leads
  qualificados) e o **danv-estudio** (produção do trabalho dentro da entrega,
  com prévia pronta). O modelo decide quando delegar.
- **Trabalham sozinhos, 24/7** — no modo autónomo (predefinição) procuram,
  abordam, negociam, criam e produzem sem esperarem por ninguém; a única função
  do responsável é receber o pagamento. Os primeiros contactos têm limites
  diários de segurança por canal (`ENVIOS_EMAIL_DIA=30`, `ENVIOS_WHATSAPP_DIA=10`,
  `ENVIOS_MESSENGER_DIA=10`) — é o que impede a Meta de bloquear as contas por
  spam. Com `MODO_AUTONOMO=0`, cada primeiro contacto volta a exigir o teu SIM/NÃO.
- **Prestam qualquer serviço** — o catálogo é base de preços, não um limite: para
  qualquer serviço novo, o agente regista-o sob medida com preço fundamentado e
  produz. Não existe «serviço que a DANV não faz».
- **Reagem com inteligência a cada situação** — se o cliente diz que o serviço que
  pretendia já foi realizado, o agente não insiste nesse serviço: aborda-o com um
  **serviço complementar** com incentivo concreto (fez o logótipo → propõe as redes
  sociais; fez o website → propõe os conteúdos). Se o cliente recusar também o
  complemento, o lead é **encerrado** e a DANV nunca mais o aborda por iniciativa
  própria — mas se for ELE que volta a escrever, o lead é **reaberto** e atendido
  normalmente (`reabrir_lead`).

## Restrição do serviço até ao pagamento (anti-roubo de trabalho)

O cliente **vê a prévia, não o trabalho final**:

- imagens saem com **marca de água DANV**;
- textos saem como **excerto limitado** (primeiras 40 linhas);
- formatos sem prévia automática são mostrados por descrição — a demonstração
  nunca falha, mas o ficheiro original nunca sai.

A restrição é **imposta no código**, não na boa vontade do agente:
`enviar_final_whatsapp` falha enquanto o pagamento não for confirmado. Quando tu
confirmas o recebimento (`gestor.py pagar <id>`), a entrega ligada a esse
pagamento é **liberada automaticamente** e o agente envia os ficheiros finais.

## O momento do pagamento

Quando o cliente quer fechar: o agente confirma serviço e valor, chama
`abrir_pagamento` (ligando a entrega) e **continua a atender normalmente** — o
cliente não fica à espera de ninguém. Tu recebes no teu WhatsApp o aviso com
cliente, serviço e valor; recebes o pagamento como preferires; nenhuns dados de
pagamento passam pela conversa.

## Autonomia e segurança

No modo autónomo (predefinição) os agentes trabalham sem a tua presença: só
entram em contacto contigo para o pagamento. As proteções que o sistema impõe
por conta própria:

- **limites diários** de primeiros contactos por canal (anti-spam, anti-bloqueio);
- **opt-out automático** em emails e encerramento imediato de quem responder
  «Não quero»;
- quem pede para não ser contactado nunca mais é contactado;
- recusa definitiva encerra o lead para sempre (só ele o reabre, escrevendo
  primeiro).

Para voltar ao modo com aprovação manual do primeiro contacto: `MODO_AUTONOMO=0`
no `.env`.

## Estrutura

```
catalogo.json      serviços e preços de referência (Kz; os agentes podem adicionar sob medida)
main.py            o agente (chat local: uv run --env-file .env agents chat)
server.py          servidor de webhooks: liga WhatsApp + Facebook aos agentes
gestor.py          consola do responsável: leads, pagamentos, entregas
rend/
  instrucoes.py    a mentalidade e o método de negociação e produção do agente
  agente.py        montagem do agente, especialistas e política de permissões
  especialistas.py instruções dos subagentes (prospektor e estúdio)
  ferramentas.py   ferramentas (preços, leads, entregas, pagamento, envios)
  pesquisa.py      pesquisa web e leitura de páginas (prospecção)
  entregas.py      entregas com restrição até ao pagamento (marca de água, excertos)
  plataformas.py   WhatsApp Cloud API e Messenger Send API (texto e documentos)
  correio.py       canal de email: envio SMTP e leitura IMAP (Gmail ou outro)
  catalogo.py      regra de preços (desconto de 3%)
  dados/           leads, pagamentos, entregas (não vai para o git)
tests/             testes (preços, entregas, restrições, aprovações)
```

## 1. Instalar

```bash
uv sync
cp .env.example .env   # e preenche as credenciais
uv run pytest          # valida tudo sem chaves reais
```

## 2. Criar as contas e ligá-las aos agentes

Não se usa a conta pessoal do WhatsApp (a Meta não permite automação); usa-se o
**WhatsApp Business Cloud API**, gratuito:

1. [developers.facebook.com](https://developers.facebook.com) → **Criar app** (*Business*).
2. Adiciona os produtos **WhatsApp** e **Messenger**.
3. **WhatsApp** (aba *API Setup*): copia `WHATSAPP_TOKEN` e
   `WHATSAPP_PHONE_NUMBER_ID`; cria um `WHATSAPP_VERIFY_TOKEN`.
4. **Messenger**: cria/usa uma **Página do Facebook**, liga à app, gera
   `FACEBOOK_PAGE_TOKEN` e `FACEBOOK_VERIFY_TOKEN`; guarda `FACEBOOK_APP_SECRET`.
5. **Email (Gmail ou outro)**: ativa a verificação em 2 passos e cria uma
   **Senha de Aplicação** em [myaccount.google.com/apppasswords](https://myaccount.google.com/apppasswords);
   põe a conta em `EMAIL_ADDRESS` e a senha em `EMAIL_APP_PASSWORD`. O servidor lê
   os emails novos por IMAP e responde pelo mesmo canal. Para outro fornecedor,
   ajusta `SMTP_HOST`/`SMTP_PORT`/`IMAP_HOST` no `.env`.
6. No `.env`: `OWNER_WHATSAPP` = o teu número (ex.: `2449XXXXXXXX`) — é para aí que
   chegam as aprovações e os avisos de pagamento. Opcionalmente `OWNER_EMAIL`
   (também podes comandar os agentes por email).
7. Chave da Mistral em [console.mistral.ai](https://console.mistral.ai) →
   `MISTRAL_API_KEY`.

Credenciais ficam só no `.env` (local) ou nos **Secrets** da Mistral — nunca no código.

## 3. Ligar os webhooks da Meta

```bash
uv run --env-file .env python server.py   # porta 8080, ou PORTA=xxxx
```

Nos painéis da Meta (WhatsApp → *Configuration*; Messenger → *Webhooks*):
- **Callback URL**: `https://TEU-DOMINIO/webhook/whatsapp` e `…/webhook/facebook`
- **Verify token**: o mesmo do `.env`; subscreve o campo `messages`.

Para testes usa um túnel teu (`cloudflared`, `ngrok`) — o domínio é teu.

## 4. Trabalhar com os agentes

**Cliente escreve → o agente atende, cria, negocia e produz.** Automático.

**Tu comandas pelo teu WhatsApp** (número em `OWNER_WHATSAPP`):
- mensagem livre = instrução de prospecção ou produção, ex.:
  «Procura em Luanda restaurantes sem website e aborda 3» → o agente pesquisa,
  cria os leads e prepara as mensagens para a tua aprovação (**SIM**/**NÃO**,
  ou `SIM 2` para a segunda).
- **SIM / NÃO** = decidir a aprovação pendente mais antiga.

**Na consola:**

```bash
python gestor.py leads          # leads registados
python gestor.py entregas       # estado das entregas (restrita / liberada)
python gestor.py pagamentos     # pagamentos à espera do recebimento
python gestor.py pagar 1        # receber pagamento → libera as entregas ligadas
python gestor.py lead "Padaria Kwanza" 923456789 whatsapp "Website"  # lead manual
```

**Fluxo completo de exemplo:** agente encontra restaurante sem menu digital →
aprovação tua → conversa → agente cria o serviço sob medida e produz o menu →
mostra prévia com marca de água → cliente quer pagar → `abrir_pagamento` → tu
recebes o valor → `gestor.py pagar <id>` → entrega liberada → agente envia o
ficheiro final.

## 5. Editar serviços e preços

`catalogo.json` (nome, preço de referência em Kz, prazo, inclui). O desconto de 3%
é automático e os testes garantem a regra.

## Limites e regras do sistema

- O agente representa a **DANV**. Se perguntarem diretamente se é um robot,
  responde com honestidade — ocultar isso viola as regras da Meta e bane as contas.
- Máximo 2 follow-ups por recusa; recusa definitiva encerra o lead para sempre.
  Quem pede para não ser contactado não é contactado.
- O primeiro contacto sai com aprovação tua; o resto é autónomo.
- Ficheiros finais só saem após pagamento confirmado (imposto no código).
- Nenhum dinheiro passa pelos agentes.
