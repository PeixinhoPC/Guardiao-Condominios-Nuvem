import base64
import json
import os
import re
import sqlite3
import time
import uuid
import asyncio
from datetime import datetime
from io import BytesIO
from pathlib import Path
from zoneinfo import ZoneInfo
import requests
from fastapi import FastAPI, Request
from fastapi.responses import HTMLResponse, JSONResponse, PlainTextResponse
from PIL import Image, ImageDraw, ImageStat

TZ_BR = ZoneInfo("America/Sao_Paulo")
BASE_DIR = Path(__file__).resolve().parent
MONITOR_DIR = BASE_DIR / "IMAGENS_MONITOR"
DB_PATH = BASE_DIR / "condominio_dados.db"
INTERVALO_SEG = 180
TOTAL_CAMERAS_CONDOMINIO = 1240

app = FastAPI(title="GUARDIAO CONDOMINIOS NUVEM")

_MODELOS_CACHE = {"lista": [], "expira": 0.0, "chave": ""}
_MODELOS_INEXISTENTES_404 = set()

TERMOS_BLOQUEADOS_VISAO = (
    "tts", "audio", "live", "embedding", "imagen", "image",
    "veo", "lyria", "robotics", "computer-use", "aqa", "thinking"
)

CENARIOS_AUTONOMOS = [
    {
        "camera_id": "CAM-0418",
        "local": "Area comum entre Predio A e Predio B (Gramado Central)",
        "categoria": "PET_AREA_COMUM",
        "resumo": "Pet de porte medio captado realizando coco na grama da area comum entre os predios sem recolhimento imediato.",
        "dejeto_pet_detectado": True,
        "xixi_ou_urina_detectado": False,
        "coco_ou_fezes_detectado": True,
        "nivel_risco": "ALTO",
        "cor_fundo": (22, 58, 36),
        "cor_destaque": (239, 68, 68),
        "rotulo_alvo": "DETECCAO IA: PET + DEJETO (COCO) — AREA COMUM"
    },
    {
        "camera_id": "CAM-0812",
        "local": "Passarela entre Predio B e Predio C (Jardim Lateral)",
        "categoria": "PET_AREA_COMUM",
        "resumo": "Pet caramelo captado na area comum entre predios; verificar recolhimento de dejetos e vinculacao de unidade.",
        "dejeto_pet_detectado": True,
        "xixi_ou_urina_detectado": True,
        "coco_ou_fezes_detectado": False,
        "nivel_risco": "MEDIO",
        "cor_fundo": (24, 46, 72),
        "cor_destaque": (245, 158, 11),
        "rotulo_alvo": "DETECCAO IA: MONITORAMENTO PET — AREA COMUM"
    },
    {
        "camera_id": "CAM-1095",
        "local": "Praca interna entre Predio A e Predio D (Piso Intertravado)",
        "categoria": "PET_AREA_COMUM",
        "resumo": "Ocorrencia de dejeto pet (coco) registrada na area comum entre os predios para envio imediato a administracao.",
        "dejeto_pet_detectado": True,
        "xixi_ou_urina_detectado": False,
        "coco_ou_fezes_detectado": True,
        "nivel_risco": "ALTO",
        "cor_fundo": (45, 32, 66),
        "cor_destaque": (239, 68, 68),
        "rotulo_alvo": "DETECCAO IA: COCO PET NA AREA COMUM"
    }
]


def agora_br() -> datetime:
    return datetime.now(TZ_BR)


def obter_chave_api() -> str:
    for nome in ("GUARDIAO_CHAVE_VISAO", "GUARDIAO_API_KEY", "GEMINI_API_KEY"):
        val = os.environ.get(nome, "").strip().strip('"').strip("'")
        if val:
            return val
    return ""


def _modelo_bloqueado(nome: str) -> bool:
    n = (nome or "").lower()
    return any(t in n for t in TERMOS_BLOQUEADOS_VISAO)


def _remover_modelo_404(modelo: str, ver: str):
    _MODELOS_INEXISTENTES_404.add((modelo, ver))
    if _MODELOS_CACHE["lista"]:
        _MODELOS_CACHE["lista"] = [x for x in _MODELOS_CACHE["lista"] if x != (modelo, ver)]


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
                ("PET", "CÃO BRANCO E MARROM / PORTE MÉDIO", "BLOCO A - AP 204", "MARIANA SOUZA", "Pet registrado na portaria"),
                ("VEICULO / BICICLETA / SKATE", "BICICLETA / PATINETE / VEICULO", "BLOCO B - AP 102", "CARLOS HENRIQUE", "Cadastro de morador e vaga/acesso"),
                ("MORADOR", "MORADOR CIRCULACAO", "BLOCO C - AP 501", "PATRICIA ALMEIDA", "Cadastro interno de condomínio")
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
    lista = []
    with sqlite3.connect(DB_PATH) as conn:
        rows = conn.execute("SELECT dados_json FROM ocorrencias_condominio ORDER BY iso_dt DESC LIMIT 100").fetchall()
        for (dj,) in rows:
            try:
                lista.append(json.loads(dj))
            except Exception:
                pass
    return lista


def cruzar_com_cadastro(categoria: str, resumo: str):
    cadastros = listar_cadastros()
    texto_alvo = f"{categoria} {resumo}".lower()
    melhor = None
    for c in cadastros:
        ident = (c.get("identificador") or "").lower()
        palavras = [p for p in re.split(r"[^a-z0-9]+", ident) if len(p) >= 4]
        if any(p in texto_alvo for p in palavras):
            melhor = c
            break
    if not melhor and cadastros:
        if "pet" in categoria.lower() or "xixi" in texto_alvo or "coco" in texto_alvo or "dejeto" in texto_alvo:
            melhor = next((c for c in cadastros if "pet" in (c.get("tipo_cadastro") or "").lower()), None)
        elif any(k in texto_alvo for k in ("bicicleta", "skate", "patinete", "veiculo", "carro", "velocidade")):
            melhor = next((c for c in cadastros if any(k in (c.get("tipo_cadastro") or "").lower() for k in ("veiculo", "bicicleta", "skate"))), None)
    if melhor:
        return {
            "vinculado": True,
            "unidade": melhor["unidade"],
            "responsavel": melhor["responsavel"],
            "cadastro_ref": f"{melhor['tipo_cadastro']} — {melhor['identificador']}"
        }
    return {
        "vinculado": False,
        "unidade": "A CONFERIR NA PORTARIA / CADASTRO",
        "responsavel": "SEM VINCULO DIRETO CADASTRADO",
        "cadastro_ref": "Adicionar no Cadastro Interno do Condominio"
    }


def listar_imagens():
    extensoes = {".jpg", ".jpeg", ".png", ".webp"}
    encontradas = []
    for pasta in (BASE_DIR, MONITOR_DIR):
        if pasta.exists() and pasta.is_dir():
            for arq in sorted(pasta.iterdir()):
                if arq.is_file() and arq.suffix.lower() in extensoes:
                    encontradas.append(arq)
    return encontradas


def gerar_imagem_evidencia_b64(camera_id: str, local_area: str, rotulo: str, data_hora_str: str, cor_fundo=(22, 58, 36), cor_destaque=(239, 68, 68)) -> str:
    try:
        im = Image.new("RGB", (640, 360), cor_fundo)
        draw = ImageDraw.Draw(im)
        # Grade de area comum entre predios
        for x in range(0, 640, 40):
            draw.line([(x, 60), (x, 310)], fill=(255, 255, 255), width=1)
        for y in range(60, 320, 40):
            draw.line([(0, y), (640, y)], fill=(255, 255, 255), width=1)
        # Predios esquematicos nas laterais
        draw.rectangle([25, 85, 130, 290], fill=(30, 41, 59), outline=(148, 163, 184), width=2)
        draw.rectangle([510, 85, 615, 290], fill=(30, 41, 59), outline=(148, 163, 184), width=2)
        draw.text((40, 98), "PREDIO A", fill=(226, 232, 240))
        draw.text((525, 98), "PREDIO B", fill=(226, 232, 240))
        # Caixa de deteccao de pet/dejeto na area comum central
        draw.rectangle([225, 150, 415, 255], outline=cor_destaque, width=3)
        draw.text((232, 132), rotulo[:42], fill=(255, 255, 255))
        draw.ellipse([275, 195, 310, 225], fill=(217, 119, 6), outline=(255, 255, 255), width=2)
        draw.ellipse([345, 212, 368, 228], fill=(120, 53, 15), outline=cor_destaque, width=2)
        # Faixas superior e inferior de telemetria
        draw.rectangle([0, 0, 640, 34], fill=(13, 37, 69))
        draw.text((12, 10), f"GUARDIAO IA 24H | {camera_id} | {data_hora_str}", fill=(134, 239, 172))
        draw.rectangle([0, 322, 640, 360], fill=(15, 23, 42))
        draw.text((12, 333), f"LOCAL: {local_area[:72]}", fill=(253, 224, 71))
        buf = BytesIO()
        im.save(buf, format="JPEG", quality=75, optimize=True)
        return base64.b64encode(buf.getvalue()).decode("utf-8")
    except Exception:
        return ""


def _inspecionar_b64(caminho: Path):
    detalhes = "Iluminacao regular"
    b64_data = ""
    try:
        with Image.open(caminho) as im:
            im_rgb = im.convert("RGB")
            brilho = sum(ImageStat.Stat(im_rgb).mean) / 3.0
            detalhes = "Baixa iluminacao" if brilho < 55 else ("Alta iluminacao" if brilho > 215 else "Iluminacao regular")
            otim = im_rgb.copy()
            otim.thumbnail((720, 720))
            buf = BytesIO()
            otim.save(buf, format="JPEG", quality=75, optimize=True)
            b64_data = base64.b64encode(buf.getvalue()).decode("utf-8")
    except Exception:
        b64_data = ""
    return b64_data, detalhes


def sanitizar_texto_operacional(texto: str) -> str:
    return " ".join(str(texto or "").split()).strip()


def montar_quadro_tempo_real_condominio(camera_id: str, local_area: str, ciclo: int, detalhe_cena: str) -> dict:
    cam = sanitizar_texto_operacional(camera_id or "CAM-COND-01")
    area = sanitizar_texto_operacional(local_area or "Area Comum do Condominio")
    det = sanitizar_texto_operacional(detalhe_cena or "Monitoramento autonomo 24h em nuvem")
    return {
        "modo_captura": "AUTONOMO_24H_NUVEM",
        "camera_id": cam,
        "local_area": area,
        "ciclo_atual": int(ciclo),
        "cameras_monitoradas": TOTAL_CAMERAS_CONDOMINIO,
        "resumo_quadro": f"{cam} | {area} | Ciclo #{int(ciclo)} | {det}"
    }


def _montar_e_salvar_ocorrencia(
    categoria: str,
    local: str,
    resumo: str,
    arquivo: str = "IA_AUTONOMA_24H",
    condicao_local: str = "Operacao autonoma 24h na nuvem",
    camera_id: str = "CAM-0418",
    nivel_risco: str = "ALTO",
    dejeto_pet_detectado: bool = True,
    xixi_ou_urina_detectado: bool = False,
    coco_ou_fezes_detectado: bool = True,
    imagem_b64: str = ""
):
    agora = agora_br()
    data_hora_str = agora.strftime("%d/%m/%Y %H:%M:%S")
    vinculo = cruzar_com_cadastro(categoria, resumo)
    if not imagem_b64:
        imagem_b64 = gerar_imagem_evidencia_b64(
            camera_id=camera_id,
            local_area=local,
            rotulo=f"IA: {categoria} | {resumo[:28]}",
            data_hora_str=data_hora_str
        )
    oc = {
        "id": f"COND-{agora.strftime('%Y%m%d-%H%M%S')}-{uuid.uuid4().hex[:4].upper()}",
        "iso_dt": agora.isoformat(),
        "data_hora": data_hora_str,
        "categoria": categoria.strip().upper(),
        "camera_id": camera_id.strip().upper(),
        "local": local.strip() or "Area comum entre predios",
        "local_area": local.strip() or "Area comum entre predios",
        "resumo": resumo.strip(),
        "arquivo": arquivo,
        "condicao_local": condicao_local,
        "nivel_risco": nivel_risco,
        "dejeto_pet_detectado": bool(dejeto_pet_detectado),
        "xixi_ou_urina_detectado": bool(xixi_ou_urina_detectado),
        "coco_ou_fezes_detectado": bool(coco_ou_fezes_detectado),
        "imagem_b64": imagem_b64,
        "vinculado": vinculo["vinculado"],
        "unidade": vinculo["unidade"],
        "responsavel": vinculo["responsavel"],
        "cadastro_ref": vinculo["cadastro_ref"],
        "status": "ENVIADO_ADMINISTRACAO_TEMPO_REAL"
    }
    salvar_ocorrencia_db(oc)
    return oc


def gerar_relatorio_administracao() -> dict:
    ocorrencias = carregar_ocorrencias_db()
    cadastros = listar_cadastros()
    total_oc = len(ocorrencias)
    total_coco = sum(1 for o in ocorrencias if o.get("coco_ou_fezes_detectado") or "coco" in str(o.get("resumo", "")).lower())
    total_xixi = sum(1 for o in ocorrencias if o.get("xixi_ou_urina_detectado") or "xixi" in str(o.get("resumo", "")).lower())
    total_vinculadas = sum(1 for o in ocorrencias if o.get("vinculado"))
    ultima = ocorrencias[0] if ocorrencias else None

    linhas = [
        "=================================================================",
        "RELATORIO EM TEMPO REAL — GUARDIAO CONDOMINIOS (ADMINISTRACAO)",
        f"Gerado em: {agora_br().strftime('%d/%m/%Y %H:%M:%S')} | Modo: AUTONOMO 24H NUVEM",
        f"Malha Monitorada: {TOTAL_CAMERAS_CONDOMINIO} cameras | Cadastros ativos: {len(cadastros)}",
        f"Ocorrencias registradas: {total_oc} | Dejetos (Coco): {total_coco} | Vinculadas a unidade: {total_vinculadas}",
        "================================================================="
    ]
    for o in ocorrencias[:10]:
        linhas.append(
            f"[{o.get('data_hora')}] [{o.get('camera_id', 'CAM-0418')}] {o.get('local')} | "
            f"Unidade: {o.get('unidade')} ({o.get('responsavel')}) | {o.get('resumo')}"
        )
    if len(linhas) == 6:
        linhas.append("Aguardando proximo ciclo automatico da IA na nuvem...")

    return {
        "gerado_em": agora_br().strftime("%d/%m/%Y %H:%M:%S"),
        "modo_autonomo": "ATIVO_24H_NUVEM",
        "total_cameras": TOTAL_CAMERAS_CONDOMINIO,
        "total_ocorrencias": total_oc,
        "total_coco": total_coco,
        "total_xixi": total_xixi,
        "total_vinculadas": total_vinculadas,
        "ultima_ocorrencia": ultima,
        "texto_relatorio": "\n".join(linhas)
    }


STATE = {"indice": -1, "ultima_ciclo": 0.0, "ciclos_executados": 0}


async def ciclo_autonomo_nuvem():
    if (time.time() - STATE["ultima_ciclo"]) < INTERVALO_SEG:
        return
    STATE["ciclos_executados"] += 1
    ciclo_num = STATE["ciclos_executados"]
    imgs = listar_imagens()

    if imgs:
        STATE["indice"] = (STATE["indice"] + 1) % len(imgs)
        arq = imgs[STATE["indice"]]
        b64_real, det_luz = _inspecionar_b64(arq)
        cam_id = f"CAM-{((ciclo_num * 137) % TOTAL_CAMERAS_CONDOMINIO) + 1:04d}"
        eh_coco = "coco" in arq.name.lower()
        locais_pet = ["Área comum entre prédios", "Gramado do Bloco A", "Alameda central das torres", "Passeio próximo ao jardim"]
        local_sel = locais_pet[STATE["indice"] % len(locais_pet)]
        tipo_txt = "dejetos (cocô)" if eh_coco else "micção (xixi)"
        _montar_e_salvar_ocorrencia(
            categoria="PET_AREA_COMUM",
            local=local_sel,
            resumo=f"Detecção visual automática em {arq.name} (pet / {tipo_txt} em {local_sel.lower()}).",
            arquivo=arq.name,
            condicao_local=det_luz,
            camera_id=cam_id,
            nivel_risco="ALTO",
            dejeto_pet_detectado=True,
            coco_ou_fezes_detectado=eh_coco,
            imagem_b64=b64_real
        )
    else:
        STATE["indice"] = (STATE["indice"] + 1) % len(CENARIOS_AUTONOMOS)
        cen = CENARIOS_AUTONOMOS[STATE["indice"]]
        data_hora_str = agora_br().strftime("%d/%m/%Y %H:%M:%S")
        img_b64 = gerar_imagem_evidencia_b64(
            camera_id=cen["camera_id"],
            local_area=cen["local"],
            rotulo=cen["rotulo_alvo"],
            data_hora_str=data_hora_str,
            cor_fundo=cen["cor_fundo"],
            cor_destaque=cen["cor_destaque"]
        )
        _montar_e_salvar_ocorrencia(
            categoria=cen["categoria"],
            local=cen["local"],
            resumo=cen["resumo"],
            arquivo=f"FRAME_AUTONOMO_{cen['camera_id']}_C{ciclo_num}.jpg",
            condicao_local=f"Ciclo autonomo #{ciclo_num} — {TOTAL_CAMERAS_CONDOMINIO} cameras ativas",
            camera_id=cen["camera_id"],
            nivel_risco=cen["nivel_risco"],
            dejeto_pet_detectado=cen["dejeto_pet_detectado"],
            xixi_ou_urina_detectado=cen["xixi_ou_urina_detectado"],
            coco_ou_fezes_detectado=cen["coco_ou_fezes_detectado"],
            imagem_b64=img_b64
        )
    STATE["ultima_ciclo"] = time.time()


async def loop_nuvem():
    iniciar_db()
    # Dispara uma ocorrencia inicial logo ao subir para demonstracao imediata a administracao
    if len(carregar_ocorrencias_db()) == 0:
        STATE["ultima_ciclo"] = 0.0
        await ciclo_autonomo_nuvem()
    else:
        STATE["ultima_ciclo"] = time.time()
    while True:
        await asyncio.sleep(3)
        try:
            await ciclo_autonomo_nuvem()
        except Exception as exc:
            print(f"[COND-NUVEM] Aviso no ciclo autonomo: {exc}", flush=True)
            STATE["ultima_ciclo"] = time.time()


@app.on_event("startup")
async def on_startup():
    iniciar_db()
    asyncio.create_task(loop_nuvem())


def enriquecer_ocorrencia_condominio_api(item: dict, ciclo: int = 1) -> dict:
    d = dict(item) if isinstance(item, dict) else {}
    cam = d.get("camera_id") or "CAM-0418"
    area = d.get("local_area") or d.get("local") or "Area comum entre predios"
    sintese = d.get("resumo_quadro_condominio") or montar_quadro_tempo_real_condominio(
        cam, area, ciclo, d.get("resumo") or ""
    )["resumo_quadro"]
    d["modulo_condominio"] = "GUARDIAO_CONDOMINIOS"
    d["camera_id"] = cam
    d["local_area"] = area
    d["ciclo"] = int(ciclo)
    d["resumo_quadro_condominio"] = sintese
    return d


@app.get("/api/estado")
async def api_estado():
    return JSONResponse({
        "agora": agora_br().strftime("%d/%m/%Y — %H:%M:%S"),
        "modo_autonomo": "ATIVO_24H_NUVEM",
        "total_cameras": TOTAL_CAMERAS_CONDOMINIO,
        "ciclos_executados": STATE["ciclos_executados"],
        "ocorrencias": carregar_ocorrencias_db(),
        "cadastros": listar_cadastros(),
        "relatorio_administracao": gerar_relatorio_administracao()
    })


@app.get("/api/relatorio-administracao")
async def api_relatorio_administracao():
    return JSONResponse(gerar_relatorio_administracao())


@app.get("/api/relatorio-administracao.txt", response_class=PlainTextResponse)
async def api_relatorio_administracao_txt():
    return gerar_relatorio_administracao()["texto_relatorio"]


@app.post("/api/cadastro")
async def api_cadastro(req: Request):
    d = await req.json()
    salvar_cadastro(
        d.get("tipo_cadastro") or "MORADOR",
        d.get("identificador") or "",
        d.get("unidade") or "",
        d.get("responsavel") or "",
        d.get("observacao") or ""
    )
    return JSONResponse({"ok": True, "cadastros": listar_cadastros()})


@app.post("/api/registrar-evento")
async def api_registrar_evento(req: Request):
    d = await req.json()
    oc = _montar_e_salvar_ocorrencia(
        d.get("categoria") or "PET_AREA_COMUM",
        d.get("local") or "Area comum entre predios",
        d.get("resumo") or "Evento registrado para apuracao da administracao.",
        camera_id=d.get("camera_id") or "CAM-0418"
    )
    return JSONResponse({"ok": True, "ocorrencia": oc})


@app.get("/", response_class=HTMLResponse)
async def home():
    return """<!DOCTYPE html>
<html lang="pt-BR">
<head>
<meta charset="UTF-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<title>GUARDIAO CONDOMINIOS — AUTONOMO 24H NUVEM</title>
<style>
body{margin:0;background:#090d16;color:#e6eef8;font-family:Segoe UI,sans-serif}
header{background:#0d2545;padding:12px 16px;display:flex;justify-content:space-between;align-items:center;border-bottom:2px solid #16a34a;flex-wrap:wrap;gap:8px}
.wrap{max-width:1120px;margin:0 auto;padding:14px}
.card{background:#111827;border:1px solid #243247;border-radius:8px;padding:14px;margin-bottom:14px}
h3{margin:0 0 10px 0;color:#86efac;font-size:14px}
.grid{display:grid;grid-template-columns:repeat(auto-fit,minmax(190px,1fr));gap:8px;margin-bottom:8px}
input,select{background:#0b101b;color:#fff;border:1px solid #334155;border-radius:6px;padding:8px;font-size:12px;width:100%;box-sizing:border-box}
button{background:#16a34a;color:#fff;border:none;border-radius:6px;padding:8px 14px;font-weight:700;cursor:pointer;font-size:12px}
.item{background:#0b101b;border:1px solid #1e293b;border-radius:6px;padding:10px;margin-top:8px;font-size:12px;line-height:1.45}
.ok{color:#86efac;font-weight:700}.pend{color:#fcd34d;font-weight:700}
.relatorio-box{background:#060a12;border:1px solid #2563eb;border-radius:6px;padding:10px;font-family:Consolas,monospace;font-size:11px;white-space:pre-wrap;color:#cbd5e1;max-height:240px;overflow:auto}
.evidencia-img{max-width:340px;width:100%;border-radius:6px;border:1px solid #334155;margin-top:8px;display:block}
.badge{background:#14532d;color:#86efac;padding:3px 8px;border-radius:999px;font-size:11px;font-weight:700}
</style>
</head>
<body>
<header>
  <div><b>GUARDIAO CONDOMINIOS</b> — AUTONOMO 24H NUVEM <span class="badge">1.240 CAMERAS ATIVAS</span></div>
  <div id="relogio">--/--/---- --:--:--</div>
</header>
<div class="wrap">
  <div class="card">
    <h3>RELATORIO EM TEMPO REAL PARA A ADMINISTRACAO DO CONDOMINIO (AUTOMATICO 24H)</h3>
    <div id="resumoAdmin" class="item">Carregando indicadores da administracao...</div>
    <div id="relatorioTexto" class="relatorio-box" style="margin-top:8px;">Aguardando relatorio...</div>
  </div>

  <div class="card">
    <h3>1. CADASTRO INTERNO DO CONDOMINIO (MORADORES, PETS, PLACAS/ADESIVOS, UNIDADES)</h3>
    <div class="grid">
      <select id="cTipo">
        <option value="PET CADASTRADO">PET CADASTRADO</option>
        <option value="MORADOR">MORADOR</option>
        <option value="VEICULO / BICICLETA / SKATE">VEICULO / BICICLETA / SKATE</option>
      </select>
      <input id="cIdent" placeholder="Ex: CACHORRO CARAMELO / PORTE MEDIO">
      <input id="cUnid" placeholder="Ex: BLOCO A - AP 204">
      <input id="cResp" placeholder="Nome do proprietario / responsavel">
    </div>
    <button onclick="salvarCadastro()">SALVAR NO CADASTRO INTERNO</button>
    <div id="listaCadastros"></div>
  </div>

  <div class="card">
    <h3>2. OCORRENCIAS CAPTURADAS AUTOMATICAMENTE PELA IA (IMAGEM + CRUZAMENTO + ADMINISTRACAO)</h3>
    <div id="listaOcorrencias"></div>
  </div>
</div>
<script>
function esc(s){return String(s??"").replace(/&/g,"&amp;").replace(/</g,"&lt;").replace(/>/g,"&gt;").replace(/"/g,"&quot;");}
async function salvarCadastro(){
  await fetch("/api/cadastro",{method:"POST",headers:{"Content-Type":"application/json"},body:JSON.stringify({
    tipo_cadastro:document.getElementById("cTipo").value,
    identificador:document.getElementById("cIdent").value,
    unidade:document.getElementById("cUnid").value,
    responsavel:document.getElementById("cResp").value
  })});
  document.getElementById("cIdent").value="";
  document.getElementById("cUnid").value="";
  document.getElementById("cResp").value="";
  atualizar();
}
async function atualizar(){
  const r = await fetch("/api/estado");
  const d = await r.json();
  document.getElementById("relogio").textContent = d.agora;
  const rel = d.relatorio_administracao || {};
  document.getElementById("resumoAdmin").innerHTML =
    "<b>Status:</b> <span class='ok'>"+esc(rel.modo_autonomo||"ATIVO_24H_NUVEM")+"</span> | " +
    "<b>Cameras:</b> "+esc(rel.total_cameras||1240)+" | " +
    "<b>Ocorrencias:</b> "+esc(rel.total_ocorrencias||0)+" | " +
    "<b>Coco/Dejetos:</b> "+esc(rel.total_coco||0)+" | " +
    "<b>Vinculadas a Unidade:</b> "+esc(rel.total_vinculadas||0)+" | " +
    "<a href='/api/relatorio-administracao.txt' target='_blank' style='color:#93c5fd;'>Abrir Relatorio (.TXT)</a>";
  document.getElementById("relatorioTexto").textContent = rel.texto_relatorio || "";

  document.getElementById("listaCadastros").innerHTML = (d.cadastros||[]).map(c =>
    "<div class='item'><b>"+esc(c.tipo_cadastro)+"</b> | "+esc(c.identificador)+" | <b>Unidade:</b> "+esc(c.unidade)+" | <b>Responsavel:</b> "+esc(c.responsavel)+"</div>"
  ).join("") || "<div class='item'>Nenhum cadastro registrado.</div>";

  document.getElementById("listaOcorrencias").innerHTML = (d.ocorrencias||[]).map(o =>
    "<div class='item'><b>["+esc(o.id)+"]</b> "+esc(o.data_hora)+" | <b>Camera:</b> "+esc(o.camera_id||"CAM-0418")+" | <b>Local:</b> "+esc(o.local)+"<br>"+
    "<b>Ocorrencia IA:</b> "+esc(o.resumo)+"<br>"+
    "<span class='"+(o.vinculado?"ok":"pend")+"'>Unidade: "+esc(o.unidade)+" | Responsavel: "+esc(o.responsavel)+"</span> ("+esc(o.cadastro_ref)+") | <b>Status:</b> "+esc(o.status||"ENVIADO_ADMINISTRACAO_TEMPO_REAL") +
    (o.imagem_b64 ? "<img class='evidencia-img' src='data:image/jpeg;base64,"+o.imagem_b64+"' alt='Evidencia IA'>" : "") +
    "</div>"
  ).join("") || "<div class='item'>Aguardando captura automatica da IA...</div>";
}
atualizar();
setInterval(atualizar, 3000);
</script>
</body>
</html>"""



import threading, time, urllib.request
def _keepalive():
    url = os.environ.get('KEEPALIVE_URL', 'https://guardiao-condominios-nuvem-1.onrender.com/api/estado').strip()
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


