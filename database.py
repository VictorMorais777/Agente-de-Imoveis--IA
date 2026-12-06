"""
Camada de persistência (SQLite nativo do Python).

Duas tabelas:
- perfil_busca: uma linha por usuário do Telegram, com as preferências de busca.
- anuncios_vistos: guarda o ID/link de cada anúncio já analisado, para nunca
  mandar a mesma mensagem duas vezes.

Guardamos "cidades", "bairros", "requisitos" e "restricoes" como JSON (texto)
dentro do SQLite porque são listas de tamanho variável — SQLite não tem tipo
array nativo, então serializar em JSON é o jeito mais simples sem precisar
de tabelas extras de relacionamento.
"""
import json
import sqlite3
from contextlib import contextmanager
from datetime import datetime

from config import DB_PATH

# Campos que o onboarding considera obrigatórios antes de liberar as buscas.
CAMPOS_OBRIGATORIOS = ["modalidade", "tipo_imovel", "cidades", "estado", "orcamento_max"]

CAMPOS_LISTA = {"cidades", "bairros", "requisitos", "restricoes"}


@contextmanager
def get_conn():
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    try:
        yield conn
        conn.commit()
    finally:
        conn.close()


def init_db():
    with get_conn() as conn:
        conn.execute("""
            CREATE TABLE IF NOT EXISTS perfil_busca (
                telegram_id INTEGER PRIMARY KEY,
                modalidade TEXT,
                tipo_imovel TEXT,
                cidades TEXT,
                estado TEXT,
                bairros TEXT,
                orcamento_max REAL,
                requisitos TEXT,
                restricoes TEXT,
                onboarding_completo INTEGER DEFAULT 0,
                criado_em TEXT,
                atualizado_em TEXT
            )
        """)
        # Migração: quem já tinha o banco criado antes do campo "estado"
        # existir não ganha a coluna automaticamente com CREATE TABLE IF
        # NOT EXISTS — adicionamos manualmente, ignorando se já existir.
        try:
            conn.execute("ALTER TABLE perfil_busca ADD COLUMN estado TEXT")
        except sqlite3.OperationalError:
            pass  # coluna já existe
        conn.execute("""
            CREATE TABLE IF NOT EXISTS anuncios_vistos (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                telegram_id INTEGER NOT NULL,
                listing_id TEXT NOT NULL,
                visto_em TEXT,
                UNIQUE(telegram_id, listing_id)
            )
        """)


def _row_to_dict(row: sqlite3.Row) -> dict:
    d = dict(row)
    for campo in CAMPOS_LISTA:
        if d.get(campo):
            d[campo] = json.loads(d[campo])
        else:
            d[campo] = []
    return d


def get_profile(telegram_id: int) -> dict | None:
    with get_conn() as conn:
        row = conn.execute(
            "SELECT * FROM perfil_busca WHERE telegram_id = ?", (telegram_id,)
        ).fetchone()
        return _row_to_dict(row) if row else None


def ensure_profile_exists(telegram_id: int):
    if get_profile(telegram_id) is None:
        agora = datetime.utcnow().isoformat()
        with get_conn() as conn:
            conn.execute(
                "INSERT INTO perfil_busca (telegram_id, criado_em, atualizado_em) "
                "VALUES (?, ?, ?)",
                (telegram_id, agora, agora),
            )


def upsert_profile_fields(telegram_id: int, novos_campos: dict):
    """
    Mescla apenas os campos não-nulos vindos da extração da IA no perfil
    existente. Listas (cidades, bairros, requisitos, restricoes) são
    concatenadas sem duplicar; os demais campos são sobrescritos.
    """
    ensure_profile_exists(telegram_id)
    atual = get_profile(telegram_id)

    sets, valores = [], []
    for campo, valor in novos_campos.items():
        if valor is None:
            continue
        if campo in CAMPOS_LISTA:
            combinado = list(dict.fromkeys(atual.get(campo, []) + list(valor)))
            sets.append(f"{campo} = ?")
            valores.append(json.dumps(combinado, ensure_ascii=False))
        else:
            sets.append(f"{campo} = ?")
            valores.append(valor)

    if not sets:
        return

    sets.append("atualizado_em = ?")
    valores.append(datetime.utcnow().isoformat())
    valores.append(telegram_id)

    with get_conn() as conn:
        conn.execute(
            f"UPDATE perfil_busca SET {', '.join(sets)} WHERE telegram_id = ?",
            valores,
        )


def campos_faltando(telegram_id: int) -> list[str]:
    perfil = get_profile(telegram_id) or {}
    faltando = []
    for campo in CAMPOS_OBRIGATORIOS:
        valor = perfil.get(campo)
        if valor in (None, "", []):
            faltando.append(campo)
    return faltando


def resetar_perfil(telegram_id: int):
    """Zera todos os campos de busca e volta onboarding_completo pra 0,
    pra pessoa recomeçar o cadastro do zero (/recomecar)."""
    agora = datetime.utcnow().isoformat()
    with get_conn() as conn:
        conn.execute(
            """
            UPDATE perfil_busca SET
                modalidade = NULL,
                tipo_imovel = NULL,
                cidades = NULL,
                estado = NULL,
                bairros = NULL,
                orcamento_max = NULL,
                requisitos = NULL,
                restricoes = NULL,
                onboarding_completo = 0,
                atualizado_em = ?
            WHERE telegram_id = ?
            """,
            (agora, telegram_id),
        )


def listar_perfis_completos() -> list[dict]:
    """Todos os perfis prontos pra entrar na busca periódica de anúncios.
    Exige "estado" preenchido (campo adicionado depois de perfis antigos já
    existirem) porque sem ele a busca na API sempre retorna 0 resultados."""
    with get_conn() as conn:
        rows = conn.execute(
            "SELECT * FROM perfil_busca WHERE onboarding_completo = 1 "
            "AND estado IS NOT NULL AND estado != ''"
        ).fetchall()
        return [_row_to_dict(row) for row in rows]


def marcar_onboarding_completo(telegram_id: int):
    with get_conn() as conn:
        conn.execute(
            "UPDATE perfil_busca SET onboarding_completo = 1 WHERE telegram_id = ?",
            (telegram_id,),
        )


def listing_ja_visto(telegram_id: int, listing_id: str) -> bool:
    with get_conn() as conn:
        row = conn.execute(
            "SELECT 1 FROM anuncios_vistos WHERE telegram_id = ? AND listing_id = ?",
            (telegram_id, listing_id),
        ).fetchone()
        return row is not None


def marcar_listing_visto(telegram_id: int, listing_id: str):
    with get_conn() as conn:
        conn.execute(
            "INSERT OR IGNORE INTO anuncios_vistos (telegram_id, listing_id, visto_em) "
            "VALUES (?, ?, ?)",
            (telegram_id, listing_id, datetime.utcnow().isoformat()),
        )
