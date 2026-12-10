from PIL import ImageStat
from PIL import ImageFilter
import pathlib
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


_ULTIMO_ERRO_LOOP = ""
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
                "INSERT INTO cadastros_condominio (tipo_cadastro, identificador, unidade, responsavel, observacao) VALUES (?, ?, ?, ?, ?)",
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
            "INSERT INTO cadastros_condominio (tipo_cadastro, identificador, unidade, responsavel, observacao) VALUES (?, ?, ?, ?, ?)",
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
    return (itens)[:1] if isinstance(itens, list) else itens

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
        "mobilidade_hoverboard_01.jpg",
        "mobilidade_skate_01.jpg",
        "mobilidade_monociclo_01.jpg",
        "mobilidade_patins_01.jpg",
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
            and f.name.lower().startswith(("pet_coco_", "pet_xixi_", "veiculo_mov_"))
        ]
        if arqs:
            return arqs
    return []

# === PERFIL_IMAGEM_COERENTE_INICIO ===

def _perfil_para_arquivo(arq):
    caminho = pathlib.Path(arq)
    with Image.open(caminho) as im:
        rgb = im.convert("RGB")
        w, h = rgb.size
        aspect = w / max(1, h)
        thumb = rgb.resize((120, max(1, int(120 * h / max(1, w)))))
        gray = thumb.convert("L")
        edges = gray.filter(ImageFilter.FIND_EDGES)

        brilho_medio = float(ImageStat.Stat(gray).mean[0])
        contraste = float(ImageStat.Stat(gray).stddev[0])
        solo_edges = float(ImageStat.Stat(edges.crop((0, int(thumb.height * 0.65), thumb.width, thumb.height))).mean[0])
        meio_edges = float(ImageStat.Stat(edges.crop((0, int(thumb.height * 0.20), thumb.width, int(thumb.height * 0.75)))).mean[0])

    # Skate / prancha em deslocamento na area externa/alameda
    if aspect < 0.85 and solo_edges >= 12.0 and brilho_medio < 135:
        return {
            "categoria": "SKATE_VIA_INTERNA",
            "rotulo_alvo": "SKATE",
            "nivel_risco": "MEDIO",
            "local": "Alameda e acesso interno - Torre 3 (CAM-M1-0405)",
            "descricao_ia": (
                f"SKATE EM DESLOCAMENTO na alameda/area externa ({w}x{h}) - "
                f"Atencao ao deslocamento acima do limite seguro de circulacao para pedestres."
            ),
            "ocorrencia_ia": (
                f"SKATE EM DESLOCAMENTO na alameda/area externa ({w}x{h}) - "
                f"Atencao ao deslocamento acima do limite seguro de circulacao para pedestres."
            ),
            "acao_sugerida": "Orientar sobre circulacao de skate e velocidade segura nas areas compartilhadas.",
            "cor_destaque": (235, 160, 20),
        }

    # Bicicleta eletrica / ciclomotor eletrico / veiculo em deslocamento
    if aspect >= 1.25 and meio_edges >= 18.0:
        eh_eletrica_leve = (contraste < 68.0)
        if eh_eletrica_leve:
            return {
                "categoria": "BICICLETA_ELETRICA_DESLOCAMENTO_VELOCIDADE",
                "rotulo_alvo": "BICICLETA ELETRICA",
                "nivel_risco": "ALTO",
                "local": "Rampa e circulacao interna - Residencial Gamaggiore (CAM-SS1-0204)",
                "descricao_ia": (
                    f"BICICLETA ELETRICA / CICLOMOTOR ELETRICO em deslocamento acima da velocidade segura "
                    f"na via/area monitorada ({w}x{h})."
                ),
                "ocorrencia_ia": (
                    f"BICICLETA ELETRICA / CICLOMOTOR ELETRICO em deslocamento acima da velocidade segura "
                    f"na via/area monitorada ({w}x{h})."
                ),
                "acao_sugerida": "Verificar deslocamento acima da velocidade na via/garagem e conferir unidade vinculada.",
                "cor_destaque": (220, 50, 50),
            }
        return {
            "categoria": "VEICULO_DESLOCAMENTO_ACIMA_VELOCIDADE",
            "rotulo_alvo": "VEICULO",
            "nivel_risco": "ALTO",
            "local": "Rampa e garagem interna - Subsolo 1 (CAM-SS1-0204)",
            "descricao_ia": (
                f"VEICULO EM DESLOCAMENTO acima da velocidade segura na via/garagem interna ({w}x{h})."
            ),
            "ocorrencia_ia": (
                f"VEICULO EM DESLOCAMENTO acima da velocidade segura na via/garagem interna ({w}x{h})."
            ),
            "acao_sugerida": "Verificar velocidade na via/garagem e conferir registro da unidade vinculada.",
            "cor_destaque": (220, 50, 50),
        }

    # Ocorrencia visual na regiao do piso/solo
    if solo_edges >= 10.0:
        return {
            "categoria": "OCORRENCIA_AREA_COMUM",
            "rotulo_alvo": "OCORRENCIA SOLO",
            "nivel_risco": "MEDIO",
            "local": "Area comum - Residencial Gamaggiore (CAM-GERAL-0001)",
            "descricao_ia": f"Elemento identificado visualmente na regiao do piso/area comum ({w}x{h}).",
            "ocorrencia_ia": f"Elemento identificado visualmente na regiao do piso/area comum ({w}x{h}).",
            "acao_sugerida": "Inspecionar o local indicado pela camera e registrar providencia.",
            "cor_destaque": (235, 160, 20),
        }

    return {
        "categoria": "MONITORAMENTO_AREA_COMUM",
        "rotulo_alvo": "MONITORAMENTO",
        "nivel_risco": "MEDIO",
        "local": "Area comum - Residencial Gamaggiore (CAM-GERAL-0001)",
        "descricao_ia": f"Cena analisada visualmente em area comum ({w}x{h}).",
        "ocorrencia_ia": f"Cena analisada visualmente em area comum ({w}x{h}).",
        "acao_sugerida": "Acompanhar no proximo ciclo de monitoramento.",
        "cor_destaque": (235, 160, 20),
    }

# === PERFIL_IMAGEM_COERENTE_FIM ===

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
    _arq_low = (nome_arquivo or "").lower()

    if "patins" in _arq_low:
        vel = None
        vel_acima = False
        resp_final = resp_base
        resumo_curto = "Deslocamento de patins em area comum/ciclovia do condominio."
        categoria_final = "MOBILIDADE_PATINS"
    elif "skate" in _arq_low:
        vel = None
        vel_acima = False
        resp_final = resp_base
        resumo_curto = "Pessoa portando skate embaixo do braco em area comum (nao esta sobre o skate)."
        categoria_final = "MOBILIDADE_SKATE_PORTADO"
    else:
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
        categoria_final = perfil.get("categoria", "OCORRENCIA_DEMO")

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
        "categoria": categoria_final,
        "resumo": resumo_curto,
        "dejeto_pet_detectado": bool(perfil.get("dejeto_pet_detectado", True)) if str(categoria_final).startswith("PET_") else False,
        "xixi_ou_urina_detectado": bool(perfil.get("xixi_ou_urina_detectado", False)),
        "coco_ou_fezes_detectado": bool(perfil.get("coco_ou_fezes_detectado", False)),
        "velocidade_estimada_kmh": vel if str(categoria_final).startswith("MOBILIDADE_") else None,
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

    salvar_ocorrencia_db(oc)
    return oc

def _proximo_arquivo_aleatorio_sem_repeticao_imediata():
    return _sortear_imagem_sem_repeticao_geral()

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
    garantir_captura_inicial()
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
      <h3 style="margin-top:0;">Ocorrencias e Evidencias ? Risco de Acidente e Dejetos Pet</h3>
      <div id="listaOcorrencias">Carregando ocorrencias...</div>
    </div>
    <div class="card">
      <h3 style="margin-top:0;">Controle Operacional ? Arquivar / Desarquivar</h3>
      <p class="meta" style="margin-top:0;">Apos analise do operador e registro da ocorrencia, arquive para limpar o painel ativo ou desarquive por periodo.</p>
      <div style="margin-bottom:14px;">
        <button class="btn" style="background:#b91c1c;width:100%;" onclick="arquivarOcorrenciaAtual()">Arquivar Ocorrencia</button>
        <div id="msgArquivar" class="meta" style="margin-top:6px;"></div>
      </div>
      <hr style="border:0;border-top:1px solid #1e293b;margin:14px 0;">
      <h4 style="margin:0 0 8px 0;">Desarquivar por Periodo (De ... Ate ...)</h4>
      <div style="display:grid;grid-template-columns:1fr 1fr;gap:8px;margin-bottom:8px;">
        <div>
          <label class="meta" style="display:block;margin-bottom:4px;">De (data/hora ou data)</label>
          <input id="desarq_de" placeholder="Ex.: 09/12/2026 00:00" style="width:100%;box-sizing:border-box;padding:8px;border-radius:6px;border:1px solid #334155;background:#0f172a;color:#e2e8f0;">
        </div>
        <div>
          <label class="meta" style="display:block;margin-bottom:4px;">Ate (data/hora ou data)</label>
          <input id="desarq_ate" placeholder="Ex.: 09/12/2026 23:59" style="width:100%;box-sizing:border-box;padding:8px;border-radius:6px;border:1px solid #334155;background:#0f172a;color:#e2e8f0;">
        </div>
      </div>
      <button class="btn sec" style="width:100%;" onclick="desarquivarPeriodo()">Desarquivar</button>
      <div id="msgDesarquivar" class="meta" style="margin-top:6px;"></div>
      <div id="listaArquivadas" class="meta" style="margin-top:12px;"></div>
    </div>
  </div>
</div>
<script>
const esc = (s) => String(s ?? "").replace(/[&<>"']/g, m => ({"&":"&amp;","<":"&lt;",">":"&gt;",'"':"&quot;","'":"&#39;"}[m]));
window.__ocSelecionadaId = "";
function selecionarOc(id) {
  window.__ocSelecionadaId = id || "";
  atualizar();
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
    const ef = d.eficiencia || {};
    const qEf = document.getElementById("quadroEficiencia");
    if (qEf) {
      qEf.innerHTML = "<b>Quadro de Analise de Eficiencia</b> ? Ocorrencias Ativas: <b>" + esc(ef.total_ocorrencias ?? 0) +
        "</b> | Risco Alto: <b>" + esc(ef.risco_alto ?? 0) +
        "</b> | Risco Medio: <b>" + esc(ef.risco_medio ?? 0) +
        "</b> | Arquivadas: <b>" + esc(ef.total_arquivadas ?? 0) +
        "</b> | Cameras: <b>" + esc(ef.cameras_monitoradas ?? 1240) + "</b>";
    }
    const ocs = (d.ocorrencias || []).filter(o => {
      const cat = String(o.categoria || "").toUpperCase();
      const ris = String(o.nivel_risco || "").toUpperCase();
      return ris !== "BAIXO" && (cat.includes("PET") || cat.includes("VEICULO") || cat.includes("ACIDENTE") || cat.includes("DEJETO") || cat.includes("VELOCIDADE"));
    });
    if (!window.__ocSelecionadaId && ocs.length) {
      window.__ocSelecionadaId = ocs[0].id || "";
    }
    const listEl = document.getElementById("listaOcorrencias");
    if (listEl) {
      listEl.innerHTML = ocs.length ? ocs.map(o => {
        const ris = String(o.nivel_risco || "MEDIO").toUpperCase();
        const cls = ris === "ALTO" ? "alto" : "medio";
        const sel = (o.id && o.id === window.__ocSelecionadaId) ? "border:2px solid #38bdf8;border-radius:8px;padding:10px;margin:8px 0;" : "cursor:pointer;";
        const imgSrc = o.imagem_b64 ? ("data:image/jpeg;base64," + o.imagem_b64) : "";
        return "<div class='item' data-id='" + esc(o.id || "") + "' style='" + sel + "' onclick='selecionarOc(this.dataset.id)'>" +
          "<span class='badge " + cls + "'>" + esc(ris) + "</span> <b>Ocorrencia " + esc(o.id || "") + "</b>" +
          "<div class='meta'>" + esc(o.data_hora || o.iso_dt || "") + " | Img: " + esc(o.arquivo_origem || "") + "</div>" +
          "<div><b>Local:</b> " + esc(o.local || "") + " (" + esc(o.camera_id || "") + ")</div>" +
          "<div><b>Ocorrencia IA:</b> " + esc(o.resumo || "") + "</div>" +
          "<div style='color:#4ade80;'><b>Unidade:</b> " + esc(o.unidade || "") + " | <b>Responsavel:</b> " + esc(o.responsavel || "") + "</div>" +
          (imgSrc ? "<div style='margin-top:8px;'><img src='" + imgSrc + "' style='max-width:100%;max-height:260px;border-radius:6px;border:1px solid #334155;'></div>" : "") +
          "</div>";
      }).join("") : "Nenhuma ocorrencia ativa de risco de acidente ou pet (xixi/coco) no momento.";
    }
    const arqList = d.arquivadas || [];
    const arqEl = document.getElementById("listaArquivadas");
    if (arqEl) {
      arqEl.innerHTML = "<b>Arquivadas no historico:</b> " + arqList.length +
        (arqList.length ? "<br>" + arqList.slice(0, 6).map(a => "? " + esc(a.id || "") + " (" + esc(a.data_hora || a.iso_dt || "") + ") ? " + esc(a.unidade || "")).join("<br>") : "");
    }
  } catch (e) {
    console.error("Erro ao atualizar painel:", e);
    const topo = document.getElementById("statusTopo");
    if (topo) topo.textContent = "Falha ao carregar estado: " + (e && e.message ? e.message : String(e));
    const listEl = document.getElementById("listaOcorrencias");
    if (listEl) listEl.textContent = "Erro ao carregar ocorrencias: " + (e && e.message ? e.message : String(e));
  }
}
async function arquivarOcorrenciaAtual() {
  const r = await fetch("/api/estado", {cache: "no-store"});
  const d = await r.json();
  const ocs = d.ocorrencias || [];
  const alvoId = window.__ocSelecionadaId || (ocs[0] && ocs[0].id) || "";
  const msg = document.getElementById("msgArquivar");
  if (!alvoId) {
    if (msg) msg.textContent = "Nenhuma ocorrencia ativa para arquivar.";
    return;
  }
  const resp = await fetch("/api/arquivar", {
    method: "POST",
    headers: {"Content-Type": "application/json"},
    body: JSON.stringify({id: alvoId})
  });
  const resJson = await resp.json();
  window.__ocSelecionadaId = "";
  if (msg) msg.textContent = resJson.ok ? ("Ocorrencia " + alvoId + " arquivada.") : "Nao foi possivel arquivar.";
  await atualizar();
}
async function desarquivarPeriodo() {
  const de = document.getElementById("desarq_de").value || "";
  const ate = document.getElementById("desarq_ate").value || "";
  const resp = await fetch("/api/desarquivar-periodo", {
    method: "POST",
    headers: {"Content-Type": "application/json"},
    body: JSON.stringify({de, ate})
  });
  const resJson = await resp.json();
  const msg = document.getElementById("msgDesarquivar");
  if (msg) msg.textContent = "Desarquivadas: " + (resJson.desarquivadas ?? 0) + " ocorrencia(s).";
  await atualizar();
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

<script>
(function() {
  function ligarBotaoCapturar() {
    const els = Array.from(document.querySelectorAll("button, a, input[type='button'], input[type='submit'], [role='button']"));
    for (const el of els) {
      const rotulo = (el.innerText || el.textContent || el.value || "").replace(/\\s+/g, " ").trim().toLowerCase();
      if (rotulo.includes("capturar") && rotulo.includes("analisar")) {
        el.disabled = false;
        el.removeAttribute("disabled");
        if (el.dataset.capturaLigada === "1") continue;
        el.dataset.capturaLigada = "1";
        el.addEventListener("click", async function(ev) {
          ev.preventDefault();
          ev.stopPropagation();
          ev.stopImmediatePropagation();
          const orig = el.innerText;
          el.disabled = true;
          el.innerText = "Analisando...";
          try {
            const resp = await fetch("/api/capturar", { method: "POST" });
            await resp.json();
            if (typeof atualizarEstado === "function") {
              await atualizarEstado();
            } else if (typeof carregarEstado === "function") {
              await carregarEstado();
            } else {
              window.location.reload();
            }
          } catch (e) {
            console.error("Erro ao capturar:", e);
          } finally {
            el.disabled = false;
            el.innerText = orig || "Capturar / Analisar Agora";
          }
        }, true);
      }
    }
  }
  document.addEventListener("DOMContentLoaded", ligarBotaoCapturar);
  setInterval(ligarBotaoCapturar, 1000);
})();
</script>

</body>
</html>"""
    return HTMLResponse(content=html)



def _arquivos_ja_vistos_set(estado_dict):
    _forcar_unica_ocorrencia_ativa()
    if isinstance(STATE, dict):
        _ocs_now = STATE.get("ocorrencias") if isinstance(STATE.get("ocorrencias"), list) else []
        _arqs_now = STATE.get("arquivadas") if isinstance(STATE.get("arquivadas"), list) else []
        if len(_ocs_now) == 0 and len(_arqs_now) == 0 and int(STATE.get("ciclo_num") or 0) == 0:
            import asyncio; asyncio.run(ciclo_autonomo_nuvem(forcar_agora=True))
    _forcar_unica_ocorrencia_ativa()
    vistos = set()
    if isinstance(estado_dict, dict):
        for lista_nome in ("ocorrencias", "arquivadas"):
            for item in (estado_dict.get(lista_nome) or []):
                if isinstance(item, dict) and item.get("arquivo_origem"):
                    vistos.add(str(item.get("arquivo_origem")).strip())
        for hist_nome in ("arquivos_usados", "historico_arquivos", "imagens_usadas"):
            for arq_nome in (estado_dict.get(hist_nome) or []):
                if arq_nome:
                    vistos.add(str(arq_nome).strip())
    return vistos

# === SORTEIO_UNICO_SEM_REPETICAO_INICIO ===

_POOL_IMAGENS_GERAL = []
_FILA_IMAGENS_GERAL = []
_USADOS_IMAGENS_GERAL = set()

def _coletar_todas_imagens_qualquer_categoria():
    exts = {".jpg", ".jpeg", ".png", ".webp", ".bmp"}
    base_dir = pathlib.Path(__file__).resolve().parent
    ignorar = {"__pycache__", ".git", ".venv", "venv", "node_modules"}
    encontradas = []
    for arq in base_dir.rglob("*"):
        if not arq.is_file():
            continue
        if arq.suffix.lower() not in exts:
            continue
        if any(part in ignorar for part in arq.parts):
            continue
        encontradas.append(arq.resolve())
    encontradas.sort(key=lambda x: str(x).lower())
    return encontradas

def _sortear_imagem_sem_repeticao_geral():
    global _POOL_IMAGENS_GERAL, _FILA_IMAGENS_GERAL, _USADOS_IMAGENS_GERAL
    pool_atual = _coletar_todas_imagens_qualquer_categoria()
    if not pool_atual:
        return None
    if [str(x) for x in _POOL_IMAGENS_GERAL] != [str(x) for x in pool_atual]:
        _POOL_IMAGENS_GERAL = pool_atual
        _FILA_IMAGENS_GERAL = []
        _USADOS_IMAGENS_GERAL = set()

    disponiveis = [
        img for img in _POOL_IMAGENS_GERAL
        if img.name not in _USADOS_IMAGENS_GERAL and str(img) not in _USADOS_IMAGENS_GERAL
    ]
    if not disponiveis:
        _USADOS_IMAGENS_GERAL = set()
        disponiveis = list(_POOL_IMAGENS_GERAL)

    if not _FILA_IMAGENS_GERAL:
        _FILA_IMAGENS_GERAL = list(disponiveis)
        random.shuffle(_FILA_IMAGENS_GERAL)

    escolhida = _FILA_IMAGENS_GERAL.pop()
    _USADOS_IMAGENS_GERAL.add(escolhida.name)
    _USADOS_IMAGENS_GERAL.add(str(escolhida))
    if isinstance(STATE, dict):
        hist = list(STATE.get("arquivos_usados") or [])
        if escolhida.name not in hist:
            hist.append(escolhida.name)
        STATE["arquivos_usados"] = hist
    return escolhida

def _forcar_unica_ocorrencia_ativa():
    if not isinstance(STATE, dict):
        return
    ocs = STATE.get("ocorrencias")
    if isinstance(ocs, list) and len(ocs) > 1:
        STATE["ocorrencias"] = [ocs[0]]

# === SORTEIO_UNICO_SEM_REPETICAO_FIM ===

async def ciclo_autonomo_nuvem(forcar_agora: bool = False):
    global STATE, _ULTIMO_ERRO_LOOP
    if not isinstance(STATE, dict):
        STATE = {}
    try:
        _ULTIMO_ERRO_LOOP = ""
        _forcar_unica_ocorrencia_ativa()
        intervalo = 180
        agora = time.time()
        ocs_atuais = STATE.get("ocorrencias") if isinstance(STATE.get("ocorrencias"), list) else []
        arqs_atuais = STATE.get("arquivadas") if isinstance(STATE.get("arquivadas"), list) else []
        sem_historico = (len(ocs_atuais) == 0 and len(arqs_atuais) == 0 and int(STATE.get("ciclo_num") or 0) == 0)
        ultima = float(STATE.get("ultima_ciclo") or 0.0)
        if not sem_historico and not forcar_agora and ultima > 0 and (agora - ultima) < intervalo:
            return None
        if not sem_historico and forcar_agora and ultima > 0 and (agora - ultima) < 15:
            return None
        arq = _sortear_imagem_sem_repeticao_geral()
        if arq is None:
            return None
        perfil = _perfil_para_arquivo(arq)
        img_b64 = _preparar_imagem_evidencia(
            arq,
            perfil.get("rotulo_alvo", "OCORRENCIA"),
            perfil.get("local", "AREA COMUM"),
            perfil.get("cor_destaque", (220, 50, 50)),
        )
        if not ("patins" in arq.name.lower() or "skate" in arq.name.lower()) and "_refinar_com_gemini_se_houver_chave" in globals():
            perfil = _refinar_com_gemini_se_houver_chave(img_b64, perfil)
        ciclo_atual = int(STATE.get("ciclo_num") or 0) + 1
        STATE["ultima_ciclo"] = agora
        STATE["ciclo_num"] = ciclo_atual
        oc = _montar_e_salvar_ocorrencia(perfil, arq.name, ciclo_atual, img_b64)
        if isinstance(oc, dict):
            STATE["ocorrencias"] = [oc]
        return oc
    except Exception as exc:
        _ULTIMO_ERRO_LOOP = f"{type(exc).__name__}: {exc}"
        return None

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
async def _on_startup():
    garantir_captura_inicial()
    asyncio.create_task(_loop_autonomo_3min())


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


@app.get("/api/estado")
async def api_estado():
    _forcar_unica_ocorrencia_ativa()
    if isinstance(STATE, dict):
        _ocs_now = STATE.get("ocorrencias") if isinstance(STATE.get("ocorrencias"), list) else []
        _arqs_now = STATE.get("arquivadas") if isinstance(STATE.get("arquivadas"), list) else []
        if len(_ocs_now) == 0 and len(_arqs_now) == 0 and int(STATE.get("ciclo_num") or 0) == 0:
            await ciclo_autonomo_nuvem(forcar_agora=True)
    _forcar_unica_ocorrencia_ativa()

    _forcar_unica_ocorrencia_ativa()
    garantir_captura_inicial()
    ocs = carregar_ocorrencias_db()
    cads = listar_cadastros()
    arqs = listar_arquivos_monitor()
    agora_ts = time.time()
    ult = float(STATE.get("ultima_ciclo") or 0.0)
    prox = max(0, int(180 - (agora_ts - ult))) if ult > 0 else 180
    total_oc = len(ocs)
    altos = sum(1 for o in ocs if str(o.get("nivel_risco", "")).upper() == "ALTO")
    medios = sum(1 for o in ocs if str(o.get("nivel_risco", "")).upper() == "MEDIO")
    ef = {
        "total_ocorrencias": total_oc,
        "risco_alto": altos,
        "risco_medio": medios,
        "total_cadastros": len(cads),
        "cameras_monitoradas": TOTAL_CAMERAS_CONDOMINIO,
    }
    ocs = [
        o for o in ocs
        if str(o.get("nivel_risco", "")).upper() != "BAIXO"
        and any(k in f"{o.get('categoria','')} {o.get('arquivo_origem','')}".upper() for k in ("PET", "COCO", "XIXI", "VEICULO", "ACIDENTE", "VELOCIDADE"))
    ]
    arq_lista = _carregar_arquivadas()
    ef["total_ocorrencias"] = len(ocs)
    ef["risco_alto"] = sum(1 for o in ocs if str(o.get("nivel_risco", "")).upper() == "ALTO")
    ef["risco_medio"] = sum(1 for o in ocs if str(o.get("nivel_risco", "")).upper() == "MEDIO")
    ef["total_arquivadas"] = len(arq_lista)
    return JSONResponse({
        "ok": True,
        "ciclo_num": int(STATE.get("ciclo_num") or (1 if ocs else 0)),
        "intervalo_seg": 180,
        "prox_ciclo_seg": prox,
        "total_imagens": len(arqs),
        "eficiencia": ef,
        "ocorrencias": ocs,
        "arquivadas": arq_lista[:20],
        "cadastros": cads,
        "ultimo_erro": _ULTIMO_ERRO_LOOP,
    })


ARQUIVADAS_DB = BASE_DIR / "ocorrencias_arquivadas.json"

def _carregar_arquivadas():
    if not ARQUIVADAS_DB.exists():
        return []
    try:
        data = json.loads(ARQUIVADAS_DB.read_text(encoding="utf-8"))
        return data if isinstance(data, list) else []
    except Exception:
        return []

def _salvar_arquivadas(lista):
    ARQUIVADAS_DB.write_text(json.dumps(lista, ensure_ascii=False, indent=2), encoding="utf-8")

def _parse_dt_flex(s: str):
    s = (s or "").strip()
    if not s:
        return None
    for fmt in ("%d/%m/%Y %H:%M:%S", "%d/%m/%Y %H:%M", "%d/%m/%Y", "%Y-%m-%d %H:%M:%S", "%Y-%m-%d %H:%M", "%Y-%m-%d"):
        try:
            return datetime.strptime(s, fmt)
        except ValueError:
            pass
    return None

def _dt_ocorrencia(oc: dict):
    for k in ("data_hora", "iso_dt"):
        val = str(oc.get(k) or "").strip()
        if not val:
            continue
        try:
            return datetime.fromisoformat(val.replace("Z", "+00:00")).replace(tzinfo=None)
        except Exception:
            pass
        dt = _parse_dt_flex(val)
        if dt:
            return dt
    return None

@app.post("/api/arquivar")
async def api_arquivar(req: Request):
    dados = await req.json()
    oc_id = str(dados.get("id") or "").strip()
    iniciar_db()
    ocs = carregar_ocorrencias_db()
    alvo = None
    restantes = []
    for o in ocs:
        if not alvo and str(o.get("id") or "") == oc_id:
            alvo = o
        else:
            restantes.append(o)
    if not alvo and ocs:
        alvo = ocs[0]
        restantes = ocs[1:]
    if not alvo:
        return JSONResponse({"ok": False, "desarquivadas": 0})
    with sqlite3.connect(DB_PATH) as conn:
        conn.execute("DELETE FROM ocorrencias_condominio")
        for o in restantes:
            conn.execute(
                "INSERT OR REPLACE INTO ocorrencias_condominio (id, iso_dt, dados_json) VALUES (?, ?, ?)",
                (o.get("id", ""), o.get("iso_dt", ""), json.dumps(o, ensure_ascii=False))
            )
        conn.commit()
    arq_lista = _carregar_arquivadas()
    alvo["arquivado_em"] = agora_br().strftime("%d/%m/%Y %H:%M:%S")
    arq_lista.insert(0, alvo)
    _salvar_arquivadas(arq_lista)
    return JSONResponse({"ok": True, "id": alvo.get("id")})

@app.post("/api/desarquivar-periodo")
async def api_desarquivar_periodo(req: Request):
    dados = await req.json()
    dt_de = _parse_dt_flex(str(dados.get("de") or dados.get("inicio") or ""))
    dt_ate = _parse_dt_flex(str(dados.get("ate") or dados.get("fim") or ""))
    arq_lista = _carregar_arquivadas()
    if not arq_lista:
        return JSONResponse({"ok": True, "desarquivadas": 0})
    manter = []
    restaurar = []
    for o in arq_lista:
        dt_o = _dt_ocorrencia(o)
        dentro = True
        if dt_de and dt_o and dt_o < dt_de:
            dentro = False
        if dt_ate and dt_o and dt_o > dt_ate:
            dentro = False
        if dentro:
            o.pop("arquivado_em", None)
            restaurar.append(o)
        else:
            manter.append(o)
    _salvar_arquivadas(manter)
    if restaurar:
        iniciar_db()
        with sqlite3.connect(DB_PATH) as conn:
            for o in restaurar:
                conn.execute(
                    "INSERT OR REPLACE INTO ocorrencias_condominio (id, iso_dt, dados_json) VALUES (?, ?, ?)",
                    (o.get("id", ""), o.get("iso_dt", ""), json.dumps(o, ensure_ascii=False))
                )
            conn.commit()
    return JSONResponse({"ok": True, "desarquivadas": len(restaurar)})

@app.post("/api/executar-agora")
async def api_executar_agora():
    garantir_captura_inicial()
    oc = await ciclo_autonomo_nuvem(forcar_agora=True)
    return JSONResponse({"ok": True, "ocorrencia": oc})

@app.post("/api/cadastros")
async def api_cadastros(req: Request):
    dados = await req.json()
    salvar_cadastro(
        str(dados.get("tipo_cadastro") or "PET"),
        str(dados.get("identificador") or ""),
        str(dados.get("unidade") or ""),
        str(dados.get("responsavel") or ""),
        str(dados.get("observacao") or ""),
    )
    return JSONResponse({"ok": True, "cadastros": listar_cadastros()})

@app.get("/relatorio-administracao.txt", response_class=PlainTextResponse)
async def relatorio_txt():
    garantir_captura_inicial()
    return PlainTextResponse(_montar_texto_relatorio_txt())

# === ROTA_CAPTURAR_AGORA_INICIO ===

@app.api_route("/api/capturar", methods=["GET", "POST"])
@app.api_route("/api/analisar-agora", methods=["GET", "POST"])
@app.api_route("/api/capturar-agora", methods=["GET", "POST"])
async def api_capturar_agora():
    if isinstance(STATE, dict):
        STATE["ultima_ciclo"] = 0.0
    oc = await ciclo_autonomo_nuvem(forcar_agora=True)
    if isinstance(STATE, dict):
        STATE["ciclo_num"] = int(STATE.get("ciclo_num") or 0) + 1
        ocs_atual = STATE.get("ocorrencias") if isinstance(STATE.get("ocorrencias"), list) else []
        if not oc and ocs_atual:
            oc = ocs_atual[0]
        if not oc and callable(globals().get("garantir_captura_inicial")):
            try:
                globals()["garantir_captura_inicial"]()
                ocs_atual = STATE.get("ocorrencias") if isinstance(STATE.get("ocorrencias"), list) else []
                oc = ocs_atual[0] if ocs_atual else None
            except Exception:
                pass
        if isinstance(oc, dict):
            STATE["ocorrencias"] = [oc]
        elif len(ocs_atual) > 1:
            STATE["ocorrencias"] = ocs_atual[:1]
    ocs = STATE.get("ocorrencias") if isinstance(STATE, dict) and isinstance(STATE.get("ocorrencias"), list) else []
    return {
        "ok": True,
        "ciclo_num": STATE.get("ciclo_num", 0) if isinstance(STATE, dict) else 0,
        "ocorrencia": ocs[0] if ocs else oc,
        "ocorrencias": ocs[:1],
        "ultimo_erro": globals().get("_ULTIMO_ERRO_LOOP", ""),
    }

# === ROTA_CAPTURAR_AGORA_FIM ===



if __name__ == "__main__":
    import uvicorn
    uvicorn.run("app:app", host="0.0.0.0", port=int(os.environ.get("PORT", 10000)))

def garantir_captura_inicial():
    global STATE
    if not isinstance(STATE, dict):
        STATE = {}
    try:
        iniciar_db()
        ocs = [
            o for o in carregar_ocorrencias_db()
            if str(o.get("nivel_risco", "")).upper() != "BAIXO"
            and any(k in f"{o.get('categoria','')} {o.get('arquivo_origem','')}".upper() for k in ("PET", "COCO", "XIXI", "VEICULO", "ACIDENTE", "VELOCIDADE"))
        ]
        if ocs:
            if not STATE.get("ultima_ciclo"):
                STATE["ultima_ciclo"] = time.time()
            if not STATE.get("ciclo_num"):
                STATE["ciclo_num"] = 1
            return
        arqs = listar_arquivos_monitor()
        if not arqs:
            return
        arq = _proximo_arquivo_aleatorio_sem_repeticao_imediata() if "_proximo_arquivo_aleatorio_sem_repeticao_imediata" in globals() else arqs[0]
        if arq is None:
            return
        perfil = _perfil_para_arquivo(arq)
        img_b64 = _preparar_imagem_evidencia(
            arq,
            perfil.get("rotulo_alvo", "OCORRENCIA"),
            perfil.get("local", "AREA COMUM"),
            perfil.get("cor_destaque", (220, 50, 50)),
        )
        if not ("patins" in arq.name.lower() or "skate" in arq.name.lower()) and "_refinar_com_gemini_se_houver_chave" in globals():
            perfil = _refinar_com_gemini_se_houver_chave(img_b64, perfil)
        agora = time.time()
        STATE["ciclo_num"] = 1
        STATE["ultima_ciclo"] = agora
        _montar_e_salvar_ocorrencia(perfil, arq.name, 1, img_b64)
    except Exception:
        pass

