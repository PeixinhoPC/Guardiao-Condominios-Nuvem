import uuid
from datetime import datetime, timezone


def _gerar_ocorrencia_nuvem(
    arquivo_origem: str,
    caminho_arquivo: str,
    analise: dict,
    ciclo_num: int,
    state: dict,
) -> dict:
    agora = datetime.now(timezone.utc).astimezone().strftime("%d/%m/%Y %H:%M:%S")
    stamp = datetime.now(timezone.utc).strftime("%Y%m%d-%H%M%S")
    sufixo = uuid.uuid4().hex[:6].upper()
    oc_id = f"OC-{stamp}-{sufixo}"

    moradores = state.get("moradores") or []
    morador = moradores[(max(1, ciclo_num) - 1) % len(moradores)] if moradores else {}

    texto_ia = analise.get("ocorrencia_ia") or analise.get("descricao_ia") or "Ocorrencia registrada."
    local = analise.get("local") or "Area comum - Residencial Gamaggiore (CAM-GERAL-0001)"

    return {
        "id": oc_id,
        "ciclo_num": ciclo_num,
        "data_hora": agora,
        "arquivo_origem": arquivo_origem,
        "caminho_imagem": caminho_arquivo,
        "imagem_url": f"/imagens/{arquivo_origem}",
        "nivel_risco": analise.get("nivel_risco") or "MEDIO",
        "categoria": analise.get("categoria") or "MONITORAMENTO_AREA_COMUM",
        "rotulo_alvo": analise.get("rotulo_alvo") or "MONITORAMENTO",
        "local": local,
        "descricao": texto_ia,
        "descricao_ia": texto_ia,
        "ocorrencia_ia": texto_ia,
        "acao_sugerida": analise.get("acao_sugerida") or "Acompanhar no proximo ciclo de monitoramento.",
        "unidade": morador.get("unidade") or "BLOCO A - AP 101",
        "responsavel": morador.get("responsavel") or "MORADOR CADASTRADO",
        "status": "ATIVA",
    }


def _endpoint_capturar_nuvem(state: dict, pasta_imagens: Path) -> dict:
    return processar_captura_nuvem(
        state=state,
        pasta_imagens=pasta_imagens,
        gerar_ocorrencia_fn=lambda **kw: _gerar_ocorrencia_nuvem(state=state, **kw),
    )
