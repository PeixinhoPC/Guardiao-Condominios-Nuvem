import asyncio
import base64
import json
import os
import random
import re
import sqlite3
import threading
import time
import urllib.request
import uuid
from datetime import datetime
from io import BytesIO
from pathlib import Path
from zoneinfo import ZoneInfo

import requests
from fastapi import FastAPI, Request
from fastapi.responses import HTMLResponse, JSONResponse, PlainTextResponse
from PIL import Image, ImageDraw

TZ_BR = ZoneInfo("America/Sao_Paulo")
BASE_DIR = Path(__file__).resolve().parent
MONITOR_DIR = BASE_DIR / "IMAGENS_MONITOR"
DB_PATH = BASE_DIR / "condominio_dados.db"
INTERVALO_SEG = 180
TOTAL_CAMERAS_CONDOMINIO = 1240
TOTAL_TORRES_GAMAGGIORE = 7
ANDARES_POR_TORRE = 20


# --- FRENTES OPERACIONAIS ORGANIZADAS DO CONDOMINIO (SEM MISTURA) ---
FRENTES_CONDOMINIO_ORDEM = {
    "1_GARAGEM_VEICULOS": [
        "Carro na contramao",
        "Estacionamento em vaga proibida / PCD / idoso / carga e descarga",
        "Veiculo parado bloqueando entrada ou saida",
        "Porta de garagem aberta ou veiculo colado sem validacao",
    ],
    "2_AREAS_COMUNS_CONVIVENCIA": [
        "Uso de area restrita fora do horario",
        "Piscina / churrasqueira / salao / playground em situacao irregular",
        "Descarte de lixo fora do local adequado",
        "Vidro ou objeto perigoso no piso",
    ],
    "3_ACESSOS_ENTREGAS_PERIMETRO": [
        "Pessoa desconhecida acompanhando morador sem passar pela portaria (tailgating)",
        "Pacote ou encomenda deixada em area comum",
        "Tentativa de acesso a area tecnica / manutencao",
        "Objeto esquecido em area compartilhada",
    ],
    "4_SAUDE_OPERACIONAL_CAMERAS": [
        "Camera offline",
        "Imagem borrada ou obstruida",
        "Angulo da camera alterado",
        "Falha de sinal sem gerar alarme falso de ocorrencia",
    ],
}

AVISO_DEMONSTRACAO = (
    "AVISO DE DEMONSTRACAO (RESIDENCIAL GAMAGGIORE — 7 TORRES DE 20 ANDARES): "
    "Imagens ilustrativas de demonstracao com associacoes a unidades/moradores/condutores "
    "apenas para ilustrar a capacidade de vinculacao do sistema. Conexoes reais as cameras "
    "do condominio so ocorrerao apos autorizacao formal."
)

PERFIS_IMAGENS_MONITOR = {
    "pet_coco_01.jpg": {
        "camera_id": "CAM-T3-0104",
        "local": "Area externa e estacionamento lateral - Torre 3 (Residencial Gamaggiore, 7 torres / 20 andares)",
        "categoria": "PET_DEJETO_COCO",
        "resumo": "Cao branco e marrom de porte medio em area externa e estacionamento lateral com indicio de dejeto solido sem recolhimento imediato.",
        "unidade": "TORRE 3 - AP 1605",
        "responsavel": "CLEBER DINIZ CAVALCANTE (PROP.) | RESPONSAVEL PET: RAISSA RIBEIRO DINIZ",
        "dejeto_pet_detectado": True,
        "xixi_ou_urina_detectado": False,
        "coco_ou_fezes_detectado": True,
        "nivel_risco": "ALTO",
        "cor_fundo": (22, 58, 36),
        "cor_destaque": (239, 68, 68),
        "rotulo_alvo": "DEMO IA: CAO BRANCO/MARROM - DEJETO SOLIDO - TORRE 3 AP 1605"
    },
    "pet_coco_02.jpg": {
        "camera_id": "CAM-T1-0208",
        "local": "Gramado junto a Torre 1 - Residencial Gamaggiore (7 torres / 20 andares)",
        "categoria": "PET_DEJETO_COCO",
        "resumo": "Cao pequeno bege/creme no gramado com registro ilustrativo de dejeto solido em area comum.",
        "unidade": "TORRE 1 - AP 0802",
        "responsavel": "LUCAS MENDES (PROP.) | RESPONSAVEL PET: LUCAS MENDES",
        "dejeto_pet_detectado": True,
        "xixi_ou_urina_detectado": False,
        "coco_ou_fezes_detectado": True,
        "nivel_risco": "ALTO",
        "cor_fundo": (24, 54, 42),
        "cor_destaque": (239, 68, 68),
        "rotulo_alvo": "DEMO IA: CAO PEQUENO BEGE/CREME - DEJETO SOLIDO - TORRE 1 AP 0802"
    },
    "pet_coco_03.jpg": {
        "camera_id": "CAM-T4-0215",
        "local": "Calcada e borda de gramado - Torre 4 (Residencial Gamaggiore, 7 torres / 20 andares)",
        "categoria": "PET_DEJETO_COCO",
        "resumo": "Cao pequeno bege/creme na calcada e borda de gramado com indicio ilustrativo de dejeto solido em area de passagem.",
        "unidade": "TORRE 4 - AP 1204",
        "responsavel": "MARIANA SOUZA (PROP.) | RESPONSAVEL PET: MARIANA SOUZA",
        "dejeto_pet_detectado": True,
        "xixi_ou_urina_detectado": False,
        "coco_ou_fezes_detectado": True,
        "nivel_risco": "ALTO",
        "cor_fundo": (28, 48, 64),
        "cor_destaque": (239, 68, 68),
        "rotulo_alvo": "DEMO IA: CAO PEQUENO BEGE - DEJETO SOLIDO - TORRE 4 AP 1204"
    },
    "pet_coco_04.jpg": {
        "camera_id": "CAM-T2-0311",
        "local": "Jardim interno e passeio pavimentado - Torre 2 (Residencial Gamaggiore, 7 torres / 20 andares)",
        "categoria": "PET_DEJETO_COCO",
        "resumo": "Pet em jardim interno e passeio pavimentado com indicio ilustrativo de dejeto solido em area comum.",
        "unidade": "TORRE 2 - AP 1901",
        "responsavel": "CARLOS HENRIQUE (PROP.) | RESPONSAVEL PET: CARLOS HENRIQUE",
        "dejeto_pet_detectado": True,
        "xixi_ou_urina_detectado": False,
        "coco_ou_fezes_detectado": True,
        "nivel_risco": "ALTO",
        "cor_fundo": (32, 46, 58),
        "cor_destaque": (239, 68, 68),
        "rotulo_alvo": "DEMO IA: PET JARDIM/PASSEIO - DEJETO SOLIDO - TORRE 2 AP 1901"
    },
    "pet_xixi_01.jpg": {
        "camera_id": "CAM-T5-0402",
        "local": "Area ajardinada e canteiro externo - Torre 5 (Residencial Gamaggiore, 7 torres / 20 andares)",
        "categoria": "PET_DEJETO_LIQUIDO",
        "resumo": "Pet em area ajardinada e canteiro externo com indicio ilustrativo de miccao em area de uso coletivo.",
        "unidade": "TORRE 5 - AP 0503",
        "responsavel": "PATRICIA ALMEIDA (PROP.) | RESPONSAVEL PET: PATRICIA ALMEIDA",
        "dejeto_pet_detectado": True,
        "xixi_ou_urina_detectado": True,
        "coco_ou_fezes_detectado": False,
        "nivel_risco": "MEDIO",
        "cor_fundo": (24, 46, 72),
        "cor_destaque": (245, 158, 11),
        "rotulo_alvo": "DEMO IA: PET CANTEIRO/GRAMADO - MICCAO - TORRE 5 AP 0503"
    },
    "pet_xixi_02.jpg": {
        "camera_id": "CAM-T6-0419",
        "local": "Gramado lateral e acesso de pedestres - Torre 6 (Residencial Gamaggiore, 7 torres / 20 andares)",
        "categoria": "PET_DEJETO_LIQUIDO",
        "resumo": "Pet proximo a gramado lateral e acesso de pedestres com indicio ilustrativo de miccao durante passeio.",
        "unidade": "TORRE 6 - AP 1402",
        "responsavel": "RAFAEL NOGUEIRA (PROP.) | RESPONSAVEL PET: RAFAEL NOGUEIRA",
        "dejeto_pet_detectado": True,
        "xixi_ou_urina_detectado": True,
        "coco_ou_fezes_detectado": False,
        "nivel_risco": "MEDIO",
        "cor_fundo": (24, 46, 72),
        "cor_destaque": (245, 158, 11),
        "rotulo_alvo": "DEMO IA: PET PASSEIO/GRAMADO - MICCAO - TORRE 6 AP 1402"
    },
    "pet_xixi_03.jpg": {
        "camera_id": "CAM-T7-0507",
        "local": "Calcada e mureta de jardim - Torre 7 (Residencial Gamaggiore, 7 torres / 20 andares)",
        "categoria": "PET_DEJETO_LIQUIDO",
        "resumo": "Pet junto a calcada e mureta de jardim com indicio ilustrativo de miccao em area comum.",
        "unidade": "TORRE 7 - AP 1104",
        "responsavel": "FERNANDA LIMA (PROP.) | RESPONSAVEL PET: FERNANDA LIMA",
        "dejeto_pet_detectado": True,
        "xixi_ou_urina_detectado": True,
        "coco_ou_fezes_detectado": False,
        "nivel_risco": "MEDIO",
        "cor_fundo": (24, 46, 72),
        "cor_destaque": (245, 158, 11),
        "rotulo_alvo": "DEMO IA: PET MURETA/CALCADA - MICCAO - TORRE 7 AP 1104"
    },
    "pet_xixi_04.jpg": {
        "camera_id": "CAM-T1-0612",
        "local": "Praca interna e area verde - Torre 1 (Residencial Gamaggiore, 7 torres / 20 andares)",
        "categoria": "PET_DEJETO_LIQUIDO",
        "resumo": "Pet em praca interna e area verde com indicio ilustrativo de miccao em ponto de circulacao de moradores.",
        "unidade": "TORRE 1 - AP 1701",
        "responsavel": "EDUARDO ROCHA (PROP.) | RESPONSAVEL PET: EDUARDO ROCHA",
        "dejeto_pet_detectado": True,
        "xixi_ou_urina_detectado": True,
        "coco_ou_fezes_detectado": False,
        "nivel_risco": "MEDIO",
        "cor_fundo": (24, 46, 72),
        "cor_destaque": (245, 158, 11),
        "rotulo_alvo": "DEMO IA: PET PRACA INTERNA - MICCAO - TORRE 1 AP 1701"
    },
    "pet_xixi_05.jpg": {
        "camera_id": "CAM-T4-0703",
        "local": "Corredor externo e faixa de grama - Torre 4 (Residencial Gamaggiore, 7 torres / 20 andares)",
        "categoria": "PET_DEJETO_LIQUIDO",
        "resumo": "Pet em corredor externo junto a faixa de grama com indicio ilustrativo de miccao em area compartilhada.",
        "unidade": "TORRE 4 - AP 0302",
        "responsavel": "CAMILA AZEVEDO (PROP.) | RESPONSAVEL PET: CAMILA AZEVEDO",
        "dejeto_pet_detectado": True,
        "xixi_ou_urina_detectado": True,
        "coco_ou_fezes_detectado": False,
        "nivel_risco": "MEDIO",
        "cor_fundo": (24, 46, 72),
        "cor_destaque": (245, 158, 11),
        "rotulo_alvo": "DEMO IA: PET FAIXA GRAMA - MICCAO - TORRE 4 AP 0302"
    },
    "pet_xixi_06.jpg": {
        "camera_id": "CAM-T3-0819",
        "local": "Area verde proxima ao estacionamento - Torre 3 (Residencial Gamaggiore, 7 torres / 20 andares)",
        "categoria": "PET_DEJETO_LIQUIDO",
        "resumo": "Pet em area verde proxima ao estacionamento com indicio ilustrativo de miccao em borda de via interna.",
        "unidade": "TORRE 3 - AP 1605",
        "responsavel": "CLEBER DINIZ CAVALCANTE (PROP.) | RESPONSAVEL PET: RAISSA RIBEIRO DINIZ",
        "dejeto_pet_detectado": True,
        "xixi_ou_urina_detectado": True,
        "coco_ou_fezes_detectado": False,
        "nivel_risco": "MEDIO",
        "cor_fundo": (24, 46, 72),
        "cor_destaque": (245, 158, 11),
        "rotulo_alvo": "DEMO IA: PET AREA VERDE - MICCAO - TORRE 3 AP 1605"
    },
    "pet_xixi_07.jpg": {
        "camera_id": "CAM-T6-EL02",
        "local": "Elevador da Torre 6 - Residencial Gamaggiore (7 torres / 20 andares)",
        "categoria": "PET_DEJETO_LIQUIDO",
        "resumo": "Pet realizando miccao no interior do elevador da Torre 6 (registro ilustrativo de demonstracao).",
        "unidade": "TORRE 6 - AP 2001",
        "responsavel": "BEATRIZ COSTA (PROP.) | RESPONSAVEL PET: BEATRIZ COSTA",
        "dejeto_pet_detectado": True,
        "xixi_ou_urina_detectado": True,
        "coco_ou_fezes_detectado": False,
        "nivel_risco": "MEDIO",
        "cor_fundo": (24, 46, 72),
        "cor_destaque": (245, 158, 11),
        "rotulo_alvo": "DEMO IA: PET ELEVADOR TORRE 6 - MICCAO - TORRE 6 AP 2001"
    },
}

STATE = {
    "ciclo_num": 0,
    "ultima_ciclo": 0.0,
    "intervalo_seg": 180,
    "ultimo_arquivo": "",
}

app = FastAPI(title="GUARDIAO CONDOMINIOS NUVEM — RESIDENCIAL GAMAGGIORE (7 TORRES / 20 ANDARES)")

TERMOS_BLOQUEADOS_VISAO = (
    "tts", "audio", "live", "embedding", "imagen", "image",
    "veo", "lyria", "robotics", "computer-use", "aqa", "thinking"
)


def agora_br() -> datetime:
    return datetime.now(TZ_BR)


def obter_chave_api() -> str:
    for nome in ("GUARDIAO_CHAVE_VISAO", "GUARDIAO_API_KEY", "GEMINI_API_KEY"):
        val = os.environ.get(nome, "").strip().strip('"').strip("'")
        if val:
            return val
    return ""


def iniciar_db():
    with sqlite3.connect(DB_PATH) as conn:
        conn.execute("""
            CREATE TABLE IF NOT EXISTS cadastros_condominio (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                tipo_cadastro TEXT,
                identificador TEXT,
                unidade TEXT,
                responsavel TEXT,
                observacao TEXT
            )
        """)
        conn.execute("""
            CREATE TABLE IF NOT EXISTS ocorrencias_condominio (
                id TEXT PRIMARY KEY,
                iso_dt TEXT,
                dados_json TEXT
            )
        """)
        conn.commit()
        qtd = conn.execute("SELECT COUNT(*) FROM cadastros_condominio").fetchone()[0]
        if qtd == 0:
            exemplos = [
                ("PET", "CAO BRANCO E MARROM / PORTE MEDIO", "TORRE 3 - AP 1605", "CLEBER DINIZ CAVALCANTE (PROP.) | CONDUTOR: RAISSA RIBEIRO DINIZ", "Demonstracao Gamaggiore — Torre 3 / 20 andares"),
                ("PET", "CAO PEQUENO BEGE CREME", "TORRE 1 - AP 0802", "LUCAS MENDES", "Demonstracao Gamaggiore — 7 torres / 20 andares"),
                ("PET", "CAO PEQUENO BEGE / CALCADA", "TORRE 4 - AP 1204", "MARIANA SOUZA", "Demonstracao Gamaggiore — 7 torres / 20 andares"),
                ("PET", "PET JARDIM / PASSEIO", "TORRE 2 - AP 1901", "CARLOS HENRIQUE", "Demonstracao Gamaggiore — 7 torres / 20 andares"),
                ("PET", "PET CANTEIRO / GRAMADO", "TORRE 5 - AP 0503", "PATRICIA ALMEIDA", "Demonstracao Gamaggiore — 7 torres / 20 andares"),
                ("PET", "PET PASSEIO / ESTACIONAMENTO", "TORRE 6 - AP 1402", "RAFAEL NOGUEIRA", "Demonstracao Gamaggiore — 7 torres / 20 andares"),
                ("PET", "PET MURETA / CORREDOR", "TORRE 7 - AP 1104", "FERNANDA LIMA", "Demonstracao Gamaggiore — 7 torres / 20 andares"),
                ("PET", "PET PRACA INTERNA", "TORRE 1 - AP 1701", "EDUARDO ROCHA", "Demonstracao Gamaggiore — 7 torres / 20 andares"),
                ("PET", "PET FAIXA GRAMA", "TORRE 4 - AP 0302", "CAMILA AZEVEDO", "Demonstracao Gamaggiore — 7 torres / 20 andares"),
                ("PET", "PET ELEVADOR TORRE 6", "TORRE 6 - AP 2001", "BEATRIZ COSTA", "Demonstracao Gamaggiore — 7 torres / 20 andares"),
            ]
            conn.executemany(
                "INSERT INTO cadastros_condominio (tipo_cadastro, identificador, unidade, responsavel, observacao) VALUES (?,,,,)",
                exemplos
            )
            conn.commit()


def listar_cadastros():
    iniciar_db()
    with sqlite3.connect(DB_PATH) as conn:
        rows = conn.execute(
            "SELECT id, tipo_cadastro, identificador, unidade, responsavel, observacao FROM cadastros_condominio ORDER BY id DESC"
        ).fetchall()
    return [
        {
            "id": r[0],
            "tipo_cadastro": r[1],
            "identificador": r[2],
            "unidade": r[3],
            "responsavel": r[4],
            "observacao": r[5]
        }
        for r in rows
    ]


def salvar_cadastro(tipo_cadastro: str, identificador: str, unidade: str, responsavel: str, observacao: str = ""):
    iniciar_db()
    with sqlite3.connect(DB_PATH) as conn:
        conn.execute(
            "INSERT INTO cadastros_condominio (tipo_cadastro, identificador, unidade, responsavel, observacao) VALUES (?,,,,)",
            (
                tipo_cadastro.strip().upper(),
                identificador.strip().upper(),
                unidade.strip().upper(),
                responsavel.strip().upper(),
                observacao.strip()
            )
        )
        conn.commit()


def salvar_ocorrencia_db(oc: dict):
    iniciar_db()
    with sqlite3.connect(DB_PATH) as conn:
        conn.execute(
            "INSERT OR REPLACE INTO ocorrencias_condominio (id, iso_dt, dados_json) VALUES (?, ?, ?)",
            (oc["id"], oc.get("iso_dt", ""), json.dumps(oc, ensure_ascii=False))
        )
        conn.commit()


def carregar_ocorrencias_db():
    iniciar_db()
    itens = []
    with sqlite3.connect(DB_PATH) as conn:
        conn.execute(
            "DELETE FROM ocorrencias_condominio WHERE dados_json LIKE '%\"imagem_b64\": \"\"%' OR dados_json LIKE '%\"imagem_b64\":null%' OR dados_json LIKE '%Evento registrado para apuracao da administracao%'"
        )
        conn.commit()
    with sqlite3.connect(DB_PATH) as conn:
        cur = conn.execute(
            "SELECT dados_json FROM ocorrencias_condominio ORDER BY rowid DESC"
        )
        for (raw,) in cur.fetchall():
            try:
                obj = json.loads(raw) if isinstance(raw, str) else raw
                if isinstance(obj, dict):
                    itens.append(obj)
            except Exception:
                pass
    return itens

def cruzar_com_cadastro(unidade_sugerida: str, responsavel_sugerido: str, categoria: str, resumo: str):
    cadastros = listar_cadastros()
    if unidade_sugerida:
        for c in cadastros:
            if (c.get("unidade") or "").strip().upper() == unidade_sugerida.strip().upper():
                resp_final = responsavel_sugerido or c["responsavel"]
                return True, c["unidade"], resp_final, f"DEMO GAMAGGIORE #{c['id']} ({c['identificador']})"
    texto_alvo = f"{categoria} {resumo}".lower()
    for c in cadastros:
        ident = (c.get("identificador") or "").lower()
        palavras = [p for p in re.split(r"[^a-z0-9]+", ident) if len(p) >= 4]
        if any(p in texto_alvo for p in palavras):
            return True, c["unidade"], c["responsavel"], f"DEMO GAMAGGIORE #{c['id']} ({c['identificador']})"
    return (
        True,
        unidade_sugerida or "TORRE 3 - AP 1605",
        responsavel_sugerido or "CLEBER DINIZ CAVALCANTE (PROP.) | CONDUTOR: RAISSA RIBEIRO DINIZ",
        "DEMO GAMAGGIORE (ASSOCIACAO ILUSTRATIVA)"
    )


def listar_arquivos_monitor() -> list[Path]:
    bloqueados = {
        "mobilidade_patinete_01.jpg",
        "mobilidade_bike_01.jpg",
    }
    candidatos = []
    if "MONITOR_DIR" in globals() and isinstance(MONITOR_DIR, Path) and MONITOR_DIR.exists():
        candidatos.append(MONITOR_DIR)
    base_dir = Path(__file__).resolve().parent / "IMAGENS_MONITOR"
    if base_dir.exists() and base_dir not in candidatos:
        candidatos.append(base_dir)
    for d in candidatos:
        arqs = [
            f for f in sorted(d.iterdir())
            if f.is_file()
            and f.suffix.lower() in {".jpg", ".jpeg", ".png", ".webp"}
            and f.name.lower() not in bloqueados
            and not any(k in f.name.lower() for k in ("carro", "veiculo", "moto", "auto", "pet", "coco", "xixi"))
        ]
        if arqs:
            return arqs
    return []

def _perfil_para_arquivo(arquivo_path: Path) -> dict:
    import hashlib

    nome = arquivo_path.name
    low = nome.lower()

    cenarios = [
        {
            "camera_id": "CAM-G1-0102",
            "local": "Estacionamento externo e patio - Setor A",
            "categoria": "VEICULO_DESLOCAMENTO_ACIMA_LIMITE",
            "tipo_veiculo_leve": "AUTOMOVEL EM DESLOCAMENTO",
            "velocidade_estimada_kmh": 36.5,
            "limite_area_kmh": 20.0,
            "limite_geral_mobilidade_kmh": 20.0,
            "resumo": "Automovel em deslocamento acima da velocidade permitida no estacionamento externo.",
            "unidade": "TORRE 1 - AP 1402",
            "responsavel": "ROBERTO COSTA (PROP.) | CONDUTOR: ROBERTO COSTA",
            "nivel_risco": "ALTO",
            "cor_fundo": (45, 28, 36),
            "cor_destaque": (239, 68, 68),
            "rotulo_alvo": "VELOCIDADE ACIMA DO LIMITE: AUTOMOVEL - 36.5 KM/H"
        },
        {
            "camera_id": "CAM-SS1-0204",
            "local": "Rampa e garagem interna - Subsolo 1",
            "categoria": "VEICULO_DESLOCAMENTO_ACIMA_LIMITE",
            "tipo_veiculo_leve": "VEICULO EM GARAGEM INTERNA",
            "velocidade_estimada_kmh": 28.0,
            "limite_area_kmh": 15.0,
            "limite_geral_mobilidade_kmh": 15.0,
            "resumo": "Veiculo em deslocamento acima da velocidade permitida na rampa/garagem interna.",
            "unidade": "TORRE 2 - AP 0803",
            "responsavel": "CARLOS HENRIQUE (PROP.) | CONDUTOR: CARLOS HENRIQUE",
            "nivel_risco": "ALTO",
            "cor_fundo": (45, 28, 36),
            "cor_destaque": (239, 68, 68),
            "rotulo_alvo": "VELOCIDADE ACIMA DO LIMITE: GARAGEM INTERNA - 28.0 KM/H"
        },
        {
            "camera_id": "CAM-V1-0301",
            "local": "Via interna de circulacao - Bloco Principal",
            "categoria": "VEICULO_DESLOCAMENTO_ACIMA_LIMITE",
            "tipo_veiculo_leve": "AUTOMOVEL EM VIA INTERNA",
            "velocidade_estimada_kmh": 39.0,
            "limite_area_kmh": 20.0,
            "limite_geral_mobilidade_kmh": 20.0,
            "resumo": "Automovel em deslocamento acima da velocidade permitida na via interna do condominio.",
            "unidade": "TORRE 4 - AP 1201",
            "responsavel": "MARCELO SOUZA (PROP.) | CONDUTOR: MARCELO SOUZA",
            "nivel_risco": "ALTO",
            "cor_fundo": (45, 28, 36),
            "cor_destaque": (239, 68, 68),
            "rotulo_alvo": "VELOCIDADE ACIMA DO LIMITE: VIA INTERNA - 39.0 KM/H"
        },
        {
            "camera_id": "CAM-M1-0405",
            "local": "Alameda e acesso interno - Torre 3",
            "categoria": "MOBILIDADE_VELOCIDADE_INCOMPATIVEL",
            "tipo_veiculo_leve": "MOTOCICLETA EM DESLOCAMENTO",
            "velocidade_estimada_kmh": 33.0,
            "limite_area_kmh": 15.0,
            "limite_geral_mobilidade_kmh": 15.0,
            "resumo": "Motocicleta em deslocamento acima da velocidade permitida na via interna.",
            "unidade": "TORRE 3 - AP 0506",
            "responsavel": "PAULO ANDRADE (PROP.) | CONDUTOR: PAULO ANDRADE",
            "nivel_risco": "ALTO",
            "cor_fundo": (24, 46, 72),
            "cor_destaque": (239, 68, 68),
            "rotulo_alvo": "VELOCIDADE ACIMA DO LIMITE: MOTOCICLETA - 33.0 KM/H"
        },
        {
            "camera_id": "CAM-T6-0618",
            "local": "Praca e passeio interno - Torre 6",
            "categoria": "MOBILIDADE_VELOCIDADE_INCOMPATIVEL",
            "tipo_veiculo_leve": "SKATE EM DESLOCAMENTO",
            "velocidade_estimada_kmh": 16.5,
            "limite_area_kmh": 6.0,
            "limite_geral_mobilidade_kmh": 10.0,
            "resumo": "Skate em deslocamento acima da velocidade permitida na area comum do condominio.",
            "unidade": "TORRE 6 - AP 0401",
            "responsavel": "RICARDO LIMA (PROP.) | CONDUTOR: LUCAS LIMA",
            "nivel_risco": "MEDIO",
            "cor_fundo": (24, 46, 72),
            "cor_destaque": (245, 158, 11),
            "rotulo_alvo": "VELOCIDADE ACIMA DO LIMITE: SKATE - 16.5 KM/H"
        },
        {
            "camera_id": "CAM-T3-0990",
            "local": "Passarela e area de lazer - Torre 3",
            "categoria": "MOBILIDADE_VELOCIDADE_INCOMPATIVEL",
            "tipo_veiculo_leve": "VEICULO DE RODAS PARALELAS EM DESLOCAMENTO",
            "velocidade_estimada_kmh": 17.0,
            "limite_area_kmh": 6.0,
            "limite_geral_mobilidade_kmh": 10.0,
            "resumo": "Veiculo com rodas paralelas em deslocamento acima da velocidade permitida no condominio.",
            "unidade": "TORRE 3 - AP 1605",
            "responsavel": "CLEBER DINIZ CAVALCANTE (PROP.) | CONDUTOR: RAISSA RIBEIRO DINIZ",
            "nivel_risco": "ALTO",
            "cor_fundo": (24, 46, 72),
            "cor_destaque": (239, 68, 68),
            "rotulo_alvo": "VELOCIDADE ACIMA DO LIMITE: RODAS PARALELAS - 17.0 KM/H"
        },
        {
            "camera_id": "CAM-T5-0512",
            "local": "Ciclovia e passeio interno - Torre 5",
            "categoria": "MOBILIDADE_VELOCIDADE_INCOMPATIVEL",
            "tipo_veiculo_leve": "MONOCICLO ELETRICO (1 RODA) EM DESLOCAMENTO",
            "velocidade_estimada_kmh": 22.5,
            "limite_area_kmh": 6.0,
            "limite_geral_mobilidade_kmh": 10.0,
            "resumo": "Veiculo eletrico de 1 roda em deslocamento acima da velocidade permitida no condominio.",
            "unidade": "TORRE 5 - AP 1102",
            "responsavel": "FERNANDO ALVES (PROP.) | CONDUTOR: FERNANDO ALVES",
            "nivel_risco": "ALTO",
            "cor_fundo": (24, 46, 72),
            "cor_destaque": (239, 68, 68),
            "rotulo_alvo": "VELOCIDADE ACIMA DO LIMITE: 1 RODA ELETRICA - 22.5 KM/H"
        },
        {
            "camera_id": "CAM-T5-0510",
            "local": "Via interna e calcada - Torre 5",
            "categoria": "MOBILIDADE_VELOCIDADE_INCOMPATIVEL",
            "tipo_veiculo_leve": "ADOLESCENTE DE BICICLETA EM CONDOMINIO",
            "velocidade_estimada_kmh": 21.0,
            "limite_area_kmh": 6.0,
            "limite_geral_mobilidade_kmh": 10.0,
            "resumo": "Adolescente de bicicleta em deslocamento acima da velocidade permitida no condominio.",
            "unidade": "TORRE 5 - AP 0704",
            "responsavel": "JULIO CESAR (PROP.) | CONDUTOR: ADOLESCENTE (TORRE 5 - AP 0704)",
            "nivel_risco": "ALTO",
            "cor_fundo": (24, 46, 72),
            "cor_destaque": (239, 68, 68),
            "rotulo_alvo": "VELOCIDADE ACIMA DO LIMITE: BICICLETA - 21.0 KM/H"
        },
    ]

    if "bike" in low or "bicicleta" in low:
        return cenarios[7]
    if "skate" in low:
        return cenarios[4]

    try:
        digest = hashlib.sha256(arquivo_path.read_bytes()).hexdigest()
        idx = int(digest[:12], 16) % len(cenarios)
    except Exception:
        idx = sum(ord(c) for c in nome) % len(cenarios)

    return cenarios[idx]


_ULTIMO_ARQUIVO_DETECCAO = None
_ULTIMO_TIPO_DETECCAO = None

def escolher_arquivo_sem_repeticao(arquivos: list[Path]) -> Path | None:
    import random
    global _ULTIMO_ARQUIVO_DETECCAO, _ULTIMO_TIPO_DETECCAO
    if not arquivos:
        return None
    if len(arquivos) == 1:
        _ULTIMO_ARQUIVO_DETECCAO = arquivos[0].name
        _ULTIMO_TIPO_DETECCAO = _perfil_para_arquivo(arquivos[0]).get("tipo_veiculo_leve")
        return arquivos[0]

    candidatos_sem_arq = [a for a in arquivos if a.name != _ULTIMO_ARQUIVO_DETECCAO] or list(arquivos)
    candidatos_sem_tipo = [
        a for a in candidatos_sem_arq
        if _perfil_para_arquivo(a).get("tipo_veiculo_leve") != _ULTIMO_TIPO_DETECCAO
    ]
    pool = candidatos_sem_tipo if candidatos_sem_tipo else candidatos_sem_arq
    escolhido = random.choice(pool)
    _ULTIMO_ARQUIVO_DETECCAO = escolhido.name
    _ULTIMO_TIPO_DETECCAO = _perfil_para_arquivo(escolhido).get("tipo_veiculo_leve")
    return escolhido


def _preparar_imagem_evidencia(arquivo_path: Path, rotulo_alvo: str, local: str, cor_destaque: tuple) -> str:
    try:
        with Image.open(arquivo_path) as im:
            im = im.convert("RGB")
            im.thumbnail((960, 640))
            w, h = im.size
            draw = ImageDraw.Draw(im)
            bx1, by1 = int(w * 0.16), int(h * 0.22)
            bx2, by2 = int(w * 0.84), int(h * 0.84)
            draw.rectangle([bx1, by1, bx2, by2], outline=cor_destaque, width=4)
            draw.rectangle([10, 10, min(w - 10, 780), 68], fill=(15, 23, 42))
            draw.text((18, 18), f"DEMO GAMAGGIORE (NAO REAL) | {rotulo_alvo[:62]}", fill=(248, 250, 252))
            draw.text((18, 42), f"Local ilustrativo: {local[:72]}", fill=(148, 163, 184))
            buf = BytesIO()
            im.save(buf, format="JPEG", quality=82)
            return base64.b64encode(buf.getvalue()).decode("ascii")
    except Exception:
        im = Image.new("RGB", (800, 460), (22, 42, 66))
        draw = ImageDraw.Draw(im)
        draw.rectangle([120, 90, 680, 380], outline=cor_destaque, width=4)
        draw.text((24, 24), f"DEMO GAMAGGIORE | {rotulo_alvo}", fill=(255, 255, 255))
        buf = BytesIO()
        im.save(buf, format="JPEG", quality=82)
        return base64.b64encode(buf.getvalue()).decode("ascii")


def _refinar_com_gemini_se_houver_chave(imagem_b64: str, perfil: dict) -> dict:
    chave = obter_chave_api()
    if not chave or not imagem_b64:
        return perfil
    try:
        url = f"https://generativelanguage.googleapis.com/v1beta/models/gemini-2.5-flash:generateContent?key={chave}"
        payload = {
            "contents": [{
                "parts": [
                    {"text": (
                        "Analise esta imagem de demonstracao de condominio (foco em pets e dejetos). "
                        "Responda em JSON curto com chaves: resumo_curto, nivel_risco (BAIXO|MEDIO|ALTO)."
                    )},
                    {"inline_data": {"mime_type": "image/jpeg", "data": imagem_b64}}
                ]
            }]
        }
        r = requests.post(url, json=payload, timeout=12)
        if r.status_code == 200:
            txt = r.json()["candidates"][0]["content"]["parts"][0]["text"]
            m = re.search(r"\{.*\}", txt, re.S)
            if m:
                data = json.loads(m.group(0))
                if data.get("resumo_curto"):
                    perfil["resumo"] = f"{perfil['resumo']} [Leitura IA: {str(data['resumo_curto']).strip()}]"
                if data.get("nivel_risco") in ("BAIXO", "MEDIO", "ALTO"):
                    perfil["nivel_risco"] = data["nivel_risco"]
    except Exception:
        pass
    return perfil


def limpar_texto(val) -> str:
    if val is None:
        return ""
    s = str(val).replace("?", "").strip()
    return re.sub(r"\s+", " ", s)

def _montar_e_salvar_ocorrencia(perfil: dict, nome_arquivo: str, ciclo_num: int, imagem_b64: str) -> dict:
    agora = agora_br()
    vinculado, unidade, responsavel, cadastro_ref = cruzar_com_cadastro(
        perfil.get("unidade", ""),
        perfil.get("responsavel", ""),
        perfil.get("categoria", ""),
        perfil.get("resumo", "")
    )
    unidade_final = unidade or perfil.get("unidade", "TORRE 1 - AP 0101")
    resp_base = responsavel or perfil.get("responsavel", "MORADOR DEMO")
    vel = perfil.get("velocidade_estimada_kmh")
    lim_area = perfil.get("limite_area_kmh", 6.0)
    lim_geral = perfil.get("limite_geral_mobilidade_kmh", 10.0)
    lim_carro = perfil.get("limite_carros_kmh", 20.0)
    tipo_veic = perfil.get("tipo_veiculo_leve", "") or "VEICULO"

    vel_acima = False
    if vel is not None:
        try:
            vel_acima = float(vel) > float(lim_area) or float(vel) > float(lim_geral)
        except Exception:
            vel_acima = True

    if perfil.get("categoria") == "MOBILIDADE_VELOCIDADE_INCOMPATIVEL" or vel is not None:
        resp_final = f"{resp_base} | CONDUZINDO: {tipo_veic} ({vel} km/h)"
        resumo_curto = f"{tipo_veic} a {vel} km/h (limite {lim_area} km/h) - {perfil.get('resumo', '').split('.')[0].strip()}."
    else:
        resp_final = resp_base
        resumo_curto = perfil.get("resumo", "").split(".")[0].strip() or "Ocorrencia registrada."

    oc = {
        "id": f"OC-{agora.strftime('%Y%m%d-%H%M%S')}-{uuid.uuid4().hex[:6].upper()}",
        "iso_dt": agora.isoformat(),
        "data_hora": agora.strftime("%d/%m/%Y %H:%M:%S"),
        "condominio": "RESIDENCIAL GAMAGGIORE (7 TORRES / 20 ANDARES - DEMO)",
        "camera_id": perfil.get("camera_id", "CAM-DEMO"),
        "local": limpar_texto(perfil.get("local", "Area comum - Residencial Gamaggiore")),
        "arquivo_origem": nome_arquivo,
        "ciclo_num": ciclo_num,
        "modo_demonstracao": True,
        "aviso_demonstracao": AVISO_DEMONSTRACAO,
        "categoria": perfil.get("categoria", "OCORRENCIA_DEMO"),
        "resumo": resumo_curto,
        "dejeto_pet_detectado": bool(perfil.get("dejeto_pet_detectado", True)) if str(perfil.get("categoria", "")).startswith("PET_") else False,
        "xixi_ou_urina_detectado": bool(perfil.get("xixi_ou_urina_detectado", False)),
        "coco_ou_fezes_detectado": bool(perfil.get("coco_ou_fezes_detectado", False)),
        "velocidade_estimada_kmh": vel if str(perfil.get("categoria", "")).startswith("MOBILIDADE_") else None,
        "limite_area_kmh": lim_area,
        "limite_geral_mobilidade_kmh": lim_geral,
        "limite_carros_kmh": lim_carro,
        "velocidade_acima_permitida": vel_acima,
        "tipo_veiculo_leve": tipo_veic if vel is not None else "",
        "risco_abalroamento": bool(perfil.get("risco_abalroamento", False)),
        "execucao_automatica_ao_conectar_cameras": True,
        "nivel_risco": perfil.get("nivel_risco", "ALTO"),
        "vinculado": vinculado,
        "unidade": unidade_final,
        "responsavel": resp_final,
        "cadastro_ref": cadastro_ref,
        "status": "ENVIADO_ADMINISTRACAO (DEMO)",
        "imagem_b64": imagem_b64
    }


    _arq_low = (nome_arquivo or "").lower()
    if "patins" in _arq_low:
        resp_final = resp_base
        resumo_curto = "Deslocamento de patins em area comum/ciclovia do condominio."
    elif "skate" in _arq_low:
        resp_final = resp_base
        resumo_curto = "Pessoa portando skate embaixo do braco em area comum (nao esta sobre o skate)."
    elif "hoverboard" in _arq_low and "automovel" in resumo_curto.lower():
        resumo_curto = f"Hoverboard / deslocamento em area comum ({vel if vel is not None else 12.0} km/h) - {perfil.get('resumo', '').split('.')[0].strip()}."
    elif "monociclo" in _arq_low and "automovel" in resumo_curto.lower():
        resumo_curto = f"Monociclo / deslocamento em area comum ({vel if vel is not None else 14.0} km/h) - {perfil.get('resumo', '').split('.')[0].strip()}."

    salvar_ocorrencia_db(oc)
    return oc

def _proximo_arquivo_aleatorio_sem_repeticao_imediata() -> Path | None:
    arquivos = listar_arquivos_monitor()
    if not arquivos:
        return None
    if len(arquivos) == 1:
        return arquivos[0]
    recentes = set()
    try:
        ocs = carregar_ocorrencias_db()
        janela = max(1, min(len(arquivos) - 1, 5))
        recentes = {str(o.get("arquivo_origem", "") or "") for o in ocs[:janela]}
    except Exception:
        recentes = set()
    opcoes = [a for a in arquivos if a.name not in recentes]
    if not opcoes:
        ultima = ""
        try:
            ocs = carregar_ocorrencias_db()
            if ocs:
                ultima = str(ocs[0].get("arquivo_origem", "") or "")
        except Exception:
            ultima = ""
        opcoes = [a for a in arquivos if a.name != ultima] or arquivos
    return random.choice(opcoes)


def _montar_texto_relatorio_txt() -> str:
    agora = agora_br().strftime("%d/%m/%Y %H:%M:%S")
    ocs = carregar_ocorrencias_db()
    atual = ocs[0] if ocs else None
    linhas = [
        "GUARDIAO CONDOMINIOS - RELATORIO ATUAL (1 OCORRENCIA / 1 IMAGEM A CADA 3 MIN)",
        f"CONDOMINIO: RESIDENCIAL GAMAGGIORE | ATUALIZADO: {agora}",
        "-" * 72,
    ]
    if not atual:
        linhas.append("Nenhuma ocorrencia registrada ainda.")
        return "\n".join(linhas)
    linhas.extend([
        f"IMAGEM: {atual.get('arquivo_origem', '')} | HORA: {atual.get('data_hora', '')} | RISCO: {atual.get('nivel_risco', '')}",
        f"LOCAL: {atual.get('local', '')} ({atual.get('camera_id', '')})",
        f"UNIDADE: {atual.get('unidade', '')} | CONDUTOR/RESPONSAVEL: {atual.get('responsavel', '')}",
        f"RESUMO: {atual.get('resumo', '')}",
        f"ENVIO: {atual.get('status', '')}",
    ])
    return "\n".join(linhas)

@app.get("/", response_class=HTMLResponse)
async def home():
    html = """<!doctype html>
<html lang="pt-BR">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>Guardiao Condominios — Residencial Gamaggiore (Demo)</title>
<style>
  body { font-family: Arial, sans-serif; background:#0b1220; color:#e2e8f0; margin:0; padding:18px; }
  .banner-demo { background:#451a03; border:1px solid #f59e0b; color:#fde68a; padding:12px 16px; border-radius:8px; margin-bottom:16px; font-size:14px; line-height:1.45; }
  .topo { display:flex; flex-wrap:wrap; justify-content:space-between; align-items:center; gap:10px; margin-bottom:14px; }
  .btn { background:#2563eb; color:#fff; border:none; padding:9px 14px; border-radius:6px; cursor:pointer; text-decoration:none; font-weight:bold; font-size:13px; }
  .btn.sec { background:#0f766e; }
  .grid { display:grid; grid-template-columns: 1.35fr 1fr; gap:16px; }
  @media (max-width: 900px) { .grid { grid-template-columns: 1fr; } }
  .card { background:#111c33; border:1px solid #1e293b; border-radius:10px; padding:14px; }
  .item { border-bottom:1px solid #1e293b; padding:12px 0; }
  .item:last-child { border-bottom:none; }
  .badge { display:inline-block; padding:2px 8px; border-radius:4px; font-size:11px; font-weight:bold; background:#1e3a8a; color:#bfdbfe; }
  .badge.alto { background:#7f1d1d; color:#fecaca; }
  .badge.medio { background:#78350f; color:#fde68a; }
  .evidencia-img { max-width:100%; max-height:240px; border-radius:8px; margin-top:8px; border:1px solid #334155; display:block; }
  .ok { color:#4ade80; font-weight:bold; }
  .meta { color:#94a3b8; font-size:12px; }
  input, select { background:#0b1220; color:#f8fafc; border:1px solid #334155; padding:7px 9px; border-radius:6px; width:100%; box-sizing:border-box; margin-bottom:8px; }
  .oc-item { background:#111827; border:2px solid #38bdf8; border-left:8px solid #38bdf8; border-radius:10px; padding:14px 16px; margin-bottom:20px; box-shadow: 0 4px 14px rgba(0,0,0,0.35); }
  .oc-item.oc-alt { background:#172033; border-color:#f59e0b; border-left:8px solid #f59e0b; }
  .oc-divisor { border:0; border-top:2px dashed #475569; margin:16px 0; }
</style>
</head>
<body>
  <div class="banner-demo">
    <strong>AVISO DE DEMONSTRACAO — RESIDENCIAL GAMAGGIORE (7 TORRES DE 20 ANDARES):</strong> As imagens exibidas sao ilustrativas de demonstracao e as associacoes a unidades/moradores/condutores sao ilustrativas apenas para demonstrar como o sistema vincula ocorrencias a cadastros. <strong>Nenhuma camera real do condominio esta conectada neste momento</strong>; conexoes reais so ocorrerao apos autorizacao formal. Ciclo automatico configurado a cada <strong>3 minutos (180s)</strong> com sorteio aleatorio sem repeticao imediata entre todas as imagens disponiveis.
  </div>
  <div class="topo">
    <div>
      <h2 style="margin:0;">Guardiao Condominios — Relatorio em Tempo Real</h2>
      <div class="meta" id="statusTopo">Carregando estado...</div>
    </div>
    <div>
      <button class="btn" onclick="forcarCiclo()">Capturar / Analisar Agora</button>
      <a class="btn sec" href="/relatorio-administracao.txt" target="_blank">Abrir / Baixar Relatorio .TXT</a>
    </div>
  </div>
  <div id="quadro-eficiencia" style="background:#0f172a;border:1px solid #334155;border-radius:8px;padding:12px 14px;margin-bottom:14px;">
  <div id="quadroEficiencia" class="card" style="margin-bottom:14px;"><b>Quadro de Analise de Eficiencia</b> ? Carregando...</div>
  <div id="eficiencia-metricas" style="display:grid;grid-template-columns:repeat(auto-fit,minmax(150px,1fr));gap:10px;font-size:13px;"></div>
</div>
<div class="grid">
    <div class="card">
      <h3 style="margin-top:0;">Ocorrencias e Evidencias (Demonstracao)</h3>
      <div id="listaOcorrencias">Aguardando captura automatica da IA...</div>
    </div>
    <div class="card">
      <h3 style="margin-top:0;">Cadastrar Unidade / Morador / Pet (Demo)</h3>
      <form onsubmit="criarCadastro(event)">
        <select id="tipo_cadastro">
          <option value="PET">PET</option>
          <option value="MORADOR">MORADOR</option>
          <option value="VEICULO / BICICLETA / SKATE">VEICULO / BICICLETA / SKATE</option>
        </select>
        <input id="identificador" placeholder="Ex.: CAO BRANCO E MARROM / PORTE MEDIO" required>
        <input id="unidade" placeholder="Ex.: TORRE 3 - AP 1605" required>
        <input id="responsavel" placeholder="Ex.: CLEBER DINIZ CAVALCANTE (PROP.) | CONDUTOR: RAISSA RIBEIRO DINIZ" required>
        <input id="observacao" placeholder="Observacao (opcional)">
        <button class="btn" type="submit">Salvar Cadastro</button>
      </form>
      <hr style="border-color:#1e293b; margin:14px 0;">
      <h4 style="margin:0 0 8px 0;">Cadastros Registrados</h4>
      <div id="listaCadastros" class="meta">Carregando...</div>
    </div>
  </div>
<script>
function esc(s) {
  return String(s || "").replace(/[&<>"']/g, m => ({"&":"&amp;","<":"&lt;",">":"&gt;",'"':"&quot;","'":"&#39;"}[m]));
}
function renderEficiencia(ef) {
  const el = document.getElementById("quadroEficiencia");
  if (!el) return;
  if (!ef || typeof ef !== "object") {
    el.innerHTML = "<b>Quadro de Analise de Eficiencia</b> ? Aguardando dados...";
    return;
  }
  const porCat = ef.por_categoria || {};
  const catsHtml = Object.keys(porCat).length
    ? Object.entries(porCat).map(([k, v]) => "<span style='margin-right:12px;'><b>" + esc(k) + ":</b> " + esc(v) + "</span>").join("")
    : "<span>Sem categorias ainda</span>";
  el.innerHTML =
    "<div style='display:flex;flex-wrap:wrap;justify-content:space-between;gap:10px;align-items:center;'>" +
      "<b>Quadro de Analise de Eficiencia</b>" +
      "<span class='meta'>Total: <b>" + esc(ef.total_ocorrencias ?? 0) + "</b> | " +
      "Alto Risco: <b>" + esc(ef.alto_risco ?? 0) + "</b> | " +
      "Medio Risco: <b>" + esc(ef.medio_risco ?? 0) + "</b> | " +
      "Excesso Velocidade: <b>" + esc(ef.excesso_velocidade ?? 0) + "</b></span>" +
    "</div>" +
    "<div class='meta' style='margin-top:6px;'>" + catsHtml + "</div>";
}
async function atualizar() {
  try {
    const r = await fetch("/api/estado", {cache: "no-store"});
    const d = await r.json();
    const topo = document.getElementById("statusTopo");
    if (topo) {
      topo.textContent =
        "Ciclo #" + (d.ciclo_num ?? 0) +
        " | Intervalo: " + (d.intervalo_seg ?? 180) + "s (3 min)" +
        " | Imagens: " + (d.total_imagens ?? 0) +
        " | Proximo ciclo em ~" + (() => {
          let pSeg = Math.max(0, Math.min(180, Number(d.prox_ciclo_seg ?? 180)));
          if (window.__proxRestanteLocal !== undefined && window.__proxRestanteLocal > 0 && pSeg > window.__proxRestanteLocal + 2) {
            pSeg = window.__proxRestanteLocal;
          }
          window.__proxRestanteLocal = pSeg;
          if (!window.__timerRegressivo180) {
            window.__timerRegressivo180 = setInterval(() => {
              if (typeof window.__proxRestanteLocal === "number" && window.__proxRestanteLocal > 0) {
                window.__proxRestanteLocal -= 1;
              }
            }, 1000);
          }
          return window.__proxRestanteLocal;
        })() + "s";
    }
    renderEficiencia(d.eficiencia);
    const ocs = d.ocorrencias || [];
    const lista = document.getElementById("listaOcorrencias");
    if (lista) {
      lista.innerHTML = ocs.length ? ocs.map((o, idx) => {
        const rClass = String(o.nivel_risco || "").toLowerCase();
        const cardClass = idx % 2 === 1 ? "oc-item oc-alt" : "oc-item";
        const divisor = idx < ocs.length - 1 ? "<hr class='oc-divisor'>" : "";
        const imgHtml = o.imagem_b64
          ? "<div style='margin-top:10px;'><img class='evidencia-img' src='data:image/jpeg;base64," + o.imagem_b64 + "' alt='Evidencia Demonstracao IA'></div>"
          : "";
        return "<div class='" + cardClass + "'>" +
          "<div class='oc-cabecalho'>" +
            "<div><span class='badge " + esc(rClass) + "'>" + esc(o.nivel_risco) + "</span> " +
            "<b>Ocorrencia #" + esc(ocs.length - idx) + "</b></div>" +
            "<span class='meta'>" + esc(o.data_hora) + " | Img: " + esc(o.arquivo_origem) + "</span>" +
          "</div>" +
          "<div class='oc-campo'><b>Local:</b> " + esc(o.local) + " (" + esc(o.camera_id) + ")</div>" +
          "<div class='oc-campo'><b>Ocorrencia IA:</b> " + esc(o.resumo) + "</div>" +
          "<div class='oc-campo'><span class='ok'>Unidade: " + esc(o.unidade) + " | Responsavel: " + esc(o.responsavel) + "</span> " +
          "<span class='meta'>(" + esc(o.cadastro_ref) + ")</span></div>" +
          "<div class='oc-campo'><span class='meta'><b>Status:</b> " + esc(o.status) + "</span></div>" +
          imgHtml +
          "</div>" + divisor;
      }).join("") : "<div class='oc-item'>Gerando primeira ocorrencia de demonstracao...</div>";
    }
    const cads = d.cadastros || [];
    const cadEl = document.getElementById("listaCadastros");
    if (cadEl) {
      cadEl.innerHTML = cads.length ? cads.map(c =>
        "<div style='padding:6px 0;border-bottom:1px solid #1e293b;'><b>" + esc(c.unidade) + "</b> ? " +
        esc(c.responsavel) + " <span class='meta'>(" + esc(c.tipo_cadastro) + ": " + esc(c.identificador) + ")</span></div>"
      ).join("") : "Nenhum cadastro.";
    }
  } catch (e) {
    console.error("Erro ao atualizar painel:", e);
  }
}
async function forcarCiclo() {
  await fetch("/api/executar-agora", {method: "POST"});
  await atualizar();
}
async function criarCadastro(ev) {
  ev.preventDefault();
  const body = {
    tipo_cadastro: document.getElementById("tipo_cadastro").value,
    identificador: document.getElementById("identificador").value,
    unidade: document.getElementById("unidade").value,
    responsavel: document.getElementById("responsavel").value,
    observacao: document.getElementById("observacao").value
  };
  await fetch("/api/cadastros", {
    method: "POST",
    headers: {"Content-Type": "application/json"},
    body: JSON.stringify(body)
  });
  ev.target.reset();
  await atualizar();
}
atualizar();
setInterval(atualizar, 3000);
</script>
</body>
</html>"""
    return HTMLResponse(content=html)


async def ciclo_autonomo_nuvem(forcar_agora: bool = False):
    global STATE
    if not isinstance(STATE, dict):
        STATE = {}
    intervalo = 180
    agora = time.time()
    ultima = float(STATE.get("ultima_ciclo") or 0.0)
    if not forcar_agora and ultima > 0 and (agora - ultima) < intervalo:
        return None
    if forcar_agora and ultima > 0 and (agora - ultima) < 10:
        return None
    arq = _proximo_arquivo_aleatorio_sem_repeticao_imediata()
    if arq is None:
        return None
    perfil = _perfil_para_arquivo(arq)
    img_b64 = _preparar_imagem_evidencia(
        arq,
        perfil.get("rotulo_alvo", "OCORRENCIA"),
        perfil.get("local", "AREA COMUM"),
        perfil.get("cor_destaque", (220, 50, 50)),
    )
    perfil = _refinar_com_gemini_se_houver_chave(img_b64, perfil)
    ciclo_atual = int(STATE.get("ciclo_num") or 0) + 1
    STATE["ultima_ciclo"] = agora
    STATE["ciclo_num"] = ciclo_atual
    oc = _montar_e_salvar_ocorrencia(perfil, arq.name, ciclo_atual, img_b64)
    return oc


import asyncio
_LOOP_TASK = None
_ULTIMO_ERRO_LOOP = None

async def _rodar_ciclo_seguro():
    global _ULTIMO_ERRO_LOOP
    try:
        res = ciclo_autonomo_nuvem(forcar_agora=True)
        if asyncio.iscoroutine(res):
            await res
        _ULTIMO_ERRO_LOOP = None
    except Exception as exc:
        _ULTIMO_ERRO_LOOP = repr(exc)

async def _loop_autonomo_3min():
    intervalo = 180
    while True:
        await asyncio.sleep(intervalo)
        await _rodar_ciclo_seguro()

@app.on_event("startup")
async def _iniciar_loop_autonomo():
    global _LOOP_TASK, STATE
    if not isinstance(STATE, dict):
        STATE = {}
    if float(STATE.get("ultima_ciclo") or 0.0) == 0.0:
        await _rodar_ciclo_seguro()
    if _LOOP_TASK is None or _LOOP_TASK.done():
        _LOOP_TASK = asyncio.create_task(_loop_autonomo_3min())

def calcular_quadro_eficiencia(ocorrencias: list) -> dict:
    ocs = ocorrencias if isinstance(ocorrencias, list) else []
    total = len(ocs)
    alto = sum(1 for o in ocs if str(o.get("nivel_risco", "")).upper() in {"ALTO", "ALTO RISCO", "CRITICO", "CR?TICO"})
    medio = sum(1 for o in ocs if str(o.get("nivel_risco", "")).upper() in {"MEDIO", "M?DIO", "MEDIO RISCO", "M?DIO RISCO"})
    vel = sum(
        1 for o in ocs
        if "veloc" in (str(o.get("resumo", "")) + " " + str(o.get("categoria", "")) + " " + str(o.get("rotulo_alvo", ""))).lower()
    )
    por_cat = {}
    for o in ocs:
        cat = str(o.get("categoria") or o.get("rotulo_alvo") or "Geral").strip() or "Geral"
        por_cat[cat] = por_cat.get(cat, 0) + 1
    return {
        "total_ocorrencias": total,
        "alto_risco": alto,
        "medio_risco": medio,
        "excesso_velocidade": vel,
        "por_categoria": por_cat,
    }

@app.get("/api/estado")
async def api_estado():
    try:
        _forcar_inicial = (float(STATE.get("ultima_ciclo") or 0.0) == 0.0) or (len(carregar_ocorrencias_db()) == 0)
        await ciclo_autonomo_nuvem(forcar_agora=_forcar_inicial)
        ocorrencias = carregar_ocorrencias_db()
        cadastros = listar_cadastros()
        arquivos = listar_arquivos_monitor()
        decorrido = time.time() - float(STATE.get("ultima_ciclo") or time.time())
        prox_seg = max(0, int(INTERVALO_SEG - decorrido))
        eficiencia = calcular_quadro_eficiencia(ocorrencias)
        return JSONResponse({
            "ok": True,
            "eficiencia": eficiencia,
            "modo_demonstracao": True,
            "aviso_demonstracao": AVISO_DEMONSTRACAO,
            "intervalo_seg": INTERVALO_SEG,
            "ciclo_num": STATE.get("ciclo_num", 0),
            "prox_ciclo_seg": prox_seg,
            "total_imagens": len(arquivos),
            "imagens_disponiveis": [p.name for p in arquivos],
            "ocorrencias": ocorrencias,
            "cadastros": cadastros
        })
    except Exception as exc:
        return JSONResponse({"ok": False, "erro": str(exc), "ocorrencias": [], "cadastros": []}, status_code=200)


@app.post("/api/executar-agora")
async def api_executar_agora():
    await ciclo_autonomo_nuvem(forcar_agora=True)
    return JSONResponse({"ok": True, "ciclo_num": STATE.get("ciclo_num", 0)})


@app.post("/api/cadastros")
async def api_cadastros(request: Request):
    dados = await request.json()
    salvar_cadastro(
        dados.get("tipo_cadastro", "PET"),
        dados.get("identificador", ""),
        dados.get("unidade", ""),
        dados.get("responsavel", ""),
        dados.get("observacao", "")
    )
    return JSONResponse({"ok": True, "cadastros": listar_cadastros()})


@app.get("/relatorio-administracao.txt", response_class=PlainTextResponse)
async def relatorio_administracao_txt():
    await ciclo_autonomo_nuvem(forcar_agora=False)
    texto = _montar_texto_relatorio_txt()
    return PlainTextResponse(
        content=texto,
        headers={"Content-Disposition": 'inline; filename="relatorio-administracao-gamaggiore-demo.txt"'}
    )


async def loop_nuvem():
    iniciar_db()
    STATE["ultima_ciclo"] = 0.0
    await ciclo_autonomo_nuvem(forcar_agora=True)
    STATE["ultima_ciclo"] = time.time()
    while True:
        await asyncio.sleep(3)
        try:
            await ciclo_autonomo_nuvem(forcar_agora=False)
        except Exception as exc:
            print(f"[COND-NUVEM] Aviso no ciclo autonomo: {exc}", flush=True)


@app.on_event("startup")
async def _on_startup():
    asyncio.create_task(loop_nuvem())


def _keepalive():
    url = os.environ.get("KEEPALIVE_URL", "https://guardiao-condominios-nuvem-1.onrender.com/api/estado").strip()
    while True:
        time.sleep(240)
        if url:
            try:
                urllib.request.urlopen(url, timeout=15).read()
            except Exception:
                pass


threading.Thread(target=_keepalive, daemon=True).start()

if __name__ == "__main__":
    import uvicorn
    uvicorn.run("app:app", host="0.0.0.0", port=int(os.environ.get("PORT", 10000)))

def garantir_captura_inicial():
    try:
        ocs = carregar_ocorrencias_db()
        if ocs:
            return
        arqs = listar_arquivos_monitor()
        if not arqs:
            return
        arq = escolher_arquivo_sem_repeticao(arqs) if "escolher_arquivo_sem_repeticao" in globals() else arqs[0]
        if arq is None:
            return
        perfil = dict(_perfil_para_arquivo(arq))
        nome_low = (arq.name or "").lower()
        if "patins" in nome_low:
            perfil["categoria"] = "MOBILIDADE_PATINS"
            perfil["resumo"] = "Pessoa em deslocamento de patins em area comum do condominio"
            perfil["velocidade_estimada_kmh"] = None
        elif "skate" in nome_low:
            perfil["categoria"] = "MOBILIDADE_SKATE_PORTADO"
            perfil["resumo"] = "Pessoa portando skate embaixo do braco em area comum (sem deslocamento sobre o skate)"
            perfil["velocidade_estimada_kmh"] = None
        img_b64 = _preparar_imagem_evidencia(arq, perfil) if "_preparar_imagem_evidencia" in globals() else ""
        ciclo_num = 1
        _montar_e_salvar_ocorrencia(perfil, arq.name, ciclo_num, img_b64)
        if isinstance(globals().get("STATE"), dict):
            agora = time.time()
            STATE["ciclo"] = ciclo_num
            STATE["ciclo_num"] = ciclo_num
            STATE["ultima_ciclo"] = agora
            STATE["ultimo_ciclo_ts"] = agora
    except Exception:
        pass

