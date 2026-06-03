# Automacao de lancamentos no Google Chat

Projeto simples para consultar lancamentos no Oracle e enviar um resumo diario para um grupo do Google Chat.

O script conta:

- quantidade de notas lancadas no dia;
- quantidade de titulos lancados no dia;
- total geral de lancamentos.

A mensagem e enviada via webhook do Google Chat.

## Como funciona

Ao executar, o script:

1. Le as configuracoes do arquivo `.env`.
2. Conecta no banco Oracle.
3. Executa duas consultas `COUNT(*)`, uma para notas e outra para titulos.
4. Filtra os dados pela data atual e pelos usuarios configurados.
5. Envia o resultado no Google Chat.

Exemplo de mensagem:

```text
Lancamos:
52 notas
12 titulos
64 no total
```

## Configuracao

Crie um arquivo `.env` na raiz do projeto com base no `.env.example`:

```env
ORACLE_USER=seu_usuario
ORACLE_PASSWORD=sua_senha
ORACLE_DSN=servidor:1521/servico
GOOGLE_CHAT_WEBHOOK_URL=https://chat.googleapis.com/v1/spaces/...
NOTAS_USUARIOS=223,136
TITULOS_USUARIOS=223,136
```

O arquivo `.env` nao deve ser enviado para o GitHub, pois contem senha e webhook.

## Instalar dependencias

```powershell
python -m pip install -r requirements.txt
```

Se estiver usando ambiente virtual:

```powershell
.\.venv\Scripts\activate
python -m pip install -r requirements.txt
```

## Rodar manualmente

```powershell
python .\lancamentos_google_chat.py
```

## Agendamento

A automacao foi pensada para rodar uma vez por dia, as `18:20`, pelo Agendador de Tarefas do Windows.

No agendamento:

- Programa/script: `python`
- Argumentos: `C:\Users\Davi\Documents\contagem de nota\lancamentos_google_chat.py`
- Iniciar em: `C:\Users\Davi\Documents\contagem de nota`

## Cuidados

- O script nao possui loop infinito.
- Cada execucao faz apenas duas consultas no Oracle.
- Existe timeout de 30 segundos nas chamadas ao banco.
- Existe trava local para evitar duas execucoes simultaneas.
- Dados sensiveis devem ficar somente no `.env`.
