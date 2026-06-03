from __future__ import annotations

import os
import sys
from datetime import datetime
from pathlib import Path

import oracledb
import requests
from dotenv import load_dotenv


SQL_TOTAL_NOTAS = """
SELECT COUNT(*) AS total_lancamentos
FROM SENIOR.E440NFC NFC
WHERE NFC.USUGER IN ({usuarios})
  AND NFC.DATENT BETWEEN :data_inicio AND :data_fim
"""

SQL_TOTAL_TITULOS = """
SELECT COUNT(*) AS total_titulos
FROM SENIOR.E501TCP TCP
WHERE TCP.USUGER IN ({usuarios})
  AND TCP.FILNFC = 0
  AND TCP.DATENT BETWEEN :data_inicio AND :data_fim
  AND TCP.CODTPT IN ('NCE', 'RVI', 'RDV', 'RDP', 'DCJ', 'DAJ', 'DAF', 'TXA')
"""

LOCK_FILE = Path(__file__).with_suffix(".lock")
ORACLE_CALL_TIMEOUT_MS = 30_000


# Busca uma variavel obrigatoria no arquivo .env.
# Se ela nao estiver preenchida, encerra com uma mensagem de erro.
def getenv_required(name: str) -> str:
    value = os.getenv(name)
    if not value:
        raise RuntimeError(f"Configure a variavel {name} no arquivo .env")
    return value


# Le a lista de usuarios do .env e valida se todos sao numeros.
# Exemplo aceito: NOTAS_USUARIOS=223,136
def parse_usuarios(env_name: str) -> list[str]:
    raw = getenv_required(env_name)
    usuarios = [usuario.strip() for usuario in raw.split(",") if usuario.strip()]
    if not usuarios:
        raise RuntimeError(f"Configure pelo menos um usuario em {env_name}")
    if not all(usuario.isdigit() for usuario in usuarios):
        raise RuntimeError(f"{env_name} deve conter apenas numeros separados por virgula")
    return usuarios


# Cria os parametros seguros para usar no IN do SQL.
# Isso evita montar o SQL colocando valores diretamente no texto da consulta.
def placeholders(usuarios: list[str], prefixo: str) -> tuple[str, dict[str, str]]:
    nomes = [f"{prefixo}{indice}" for indice in range(len(usuarios))]
    binds = dict(zip(nomes, usuarios))
    return ", ".join(f":{nome}" for nome in nomes), binds


# Executa uma consulta COUNT no Oracle e retorna o total encontrado.
# Ela recebe o SQL, os usuarios, a data do dia e o prefixo dos parametros.
def contar_lancamentos(
    connection: oracledb.Connection,
    sql_template: str,
    usuarios: list[str],
    data: str,
    prefixo: str,
) -> int:
    usuarios_sql, usuarios_binds = placeholders(usuarios, prefixo)
    sql = sql_template.format(usuarios=usuarios_sql)
    params = {
        **usuarios_binds,
        "data_inicio": data,
        "data_fim": data,
    }

    with connection.cursor() as cursor:
        cursor.execute(sql, params)
        row = cursor.fetchone()
        return int(row[0] if row else 0)


# Cria um arquivo de trava para impedir duas execucoes ao mesmo tempo.
# Se a automacao ja estiver rodando, o script encerra sem consultar o banco.
def criar_lock() -> None:
    try:
        fd = os.open(str(LOCK_FILE), os.O_CREAT | os.O_EXCL | os.O_WRONLY)
    except FileExistsError:
        print("A automacao ja esta em execucao. Encerrando para evitar duplicidade.")
        sys.exit(0)

    with os.fdopen(fd, "w", encoding="utf-8") as lock:
        lock.write(f"pid={os.getpid()}\n")
        lock.write(f"inicio={datetime.now().isoformat()}\n")


# Remove o arquivo de trava quando a execucao termina.
# Isso libera a automacao para rodar novamente no proximo agendamento.
def remover_lock() -> None:
    try:
        LOCK_FILE.unlink()
    except FileNotFoundError:
        pass


# Monta a mensagem final e envia para o grupo do Google Chat pelo webhook.
def enviar_google_chat(webhook_url: str, notas: int, titulos: int) -> None:
    total = notas + titulos
    mensagem = f"Lancamos:\n{notas} notas\n{titulos} titulos\n{total} no total"

    response = requests.post(webhook_url, json={"text": mensagem}, timeout=30)
    response.raise_for_status()


# Funcao principal da automacao.
# Carrega configuracoes, conecta no Oracle, conta notas/titulos e envia o aviso.
def main() -> None:
    criar_lock()
    load_dotenv()

    try:
        oracle_user = getenv_required("ORACLE_USER")
        oracle_password = getenv_required("ORACLE_PASSWORD")
        oracle_dsn = getenv_required("ORACLE_DSN")
        webhook_url = getenv_required("GOOGLE_CHAT_WEBHOOK_URL")
        notas_usuarios = parse_usuarios("NOTAS_USUARIOS")
        titulos_usuarios = parse_usuarios("TITULOS_USUARIOS")

        hoje = datetime.now().strftime("%d%m%Y")

        with oracledb.connect(
            user=oracle_user,
            password=oracle_password,
            dsn=oracle_dsn,
        ) as connection:
            connection.call_timeout = ORACLE_CALL_TIMEOUT_MS
            notas = contar_lancamentos(
                connection,
                SQL_TOTAL_NOTAS,
                notas_usuarios,
                hoje,
                "nota_usuario",
            )
            titulos = contar_lancamentos(
                connection,
                SQL_TOTAL_TITULOS,
                titulos_usuarios,
                hoje,
                "titulo_usuario",
            )

        enviar_google_chat(webhook_url, notas, titulos)
        print(f"Mensagem enviada: {notas} notas, {titulos} titulos, {notas + titulos} no total")
    finally:
        remover_lock()


if __name__ == "__main__":
    main()
