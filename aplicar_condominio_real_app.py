import pathlib, py_compile

p = pathlib.Path("app.py")
txt = p.read_text(encoding="utf-8", errors="ignore")

bloco_condominio = '''def sanitizar_texto_operacional(texto: str) -> str:
    return " ".join(str(texto or "").split()).strip()


def montar_quadro_tempo_real_condominio(camera_id: str, local_area: str, ciclo: int, detalhe_cena: str) -> dict:
    cam = sanitizar_texto_operacional(camera_id or "CAM-COND-01")
    area = sanitizar_texto_operacional(local_area or "Area Comum do Condominio")
    det = sanitizar_texto_operacional(detalhe_cena or "Simulacao continua de captura na nuvem (pre-integracao as 1.000+ cameras)")
    return {
        "modo_captura": "QUADROS_TEMPO_REAL_SIMULADOS",
        "camera_id": cam,
        "local_area": area,
        "ciclo_atual": int(ciclo),
        "integracao_1000_cameras": "AGUARDANDO_LIBERACAO_CONDOMINIO",
        "resumo_quadro": f"{cam} | {area} | Ciclo #{int(ciclo)} | {det}"
    }


def _schema_condominio_pets() -> dict:
    return {
        "type": "OBJECT",
        "properties": {
            "resumo_tecnico": {"type": "STRING"},
            "nivel_risco": {
                "type": "STRING",
                "enum": ["NORMAL", "OBSERVACAO", "ATENCAO_ELEVADA", "ALTO_RISCO"]
            },
            "dejeto_pet_detectado": {"type": "BOOLEAN"},
            "xixi_ou_urina_detectado": {"type": "BOOLEAN"},
            "coco_ou_fezes_detectado": {"type": "BOOLEAN"},
            "dejetos_pet": {
                "type": "ARRAY",
                "items": {
                    "type": "OBJECT",
                    "properties": {
                        "tipo_residuo": {"type": "STRING"},
                        "localizacao_no_piso_ou_area": {"type": "STRING"},
                        "risco_acidente_ou_higiene": {"type": "STRING"},
                        "vinculo_condutor_ou_unidade": {"type": "STRING"},
                        "caixa_normalizada_1000": {
                            "type": "ARRAY",
                            "items": {"type": "INTEGER"}
                        }
                    },
                    "required": [
                        "tipo_residuo",
                        "localizacao_no_piso_ou_area",
                        "risco_acidente_ou_higiene",
                        "vinculo_condutor_ou_unidade",
                        "caixa_normalizada_1000"
                    ]
                }
            },
            "pessoas": {
                "type": "ARRAY",
                "items": {
                    "type": "OBJECT",
                    "properties": {
                        "identificador": {"type": "STRING"},
                        "papel_condominio": {"type": "STRING"},
                        "sexo_aparente": {"type": "STRING"},
                        "vestimenta": {"type": "STRING"},
                        "postura_e_acao": {"type": "STRING"},
                        "vinculo_com_pet_ou_unidade": {"type": "STRING"}
                    },
                    "required": [
                        "identificador",
                        "papel_condominio",
                        "sexo_aparente",
                        "vestimenta",
                        "postura_e_acao",
                        "vinculo_com_pet_ou_unidade"
                    ]
                }
            },
            "objetos_e_elementos": {
                "type": "ARRAY",
                "items": {
                    "type": "OBJECT",
                    "properties": {
                        "nome": {"type": "STRING"},
                        "localizacao_na_cena": {"type": "STRING"},
                        "caracteristicas": {"type": "STRING"}
                    },
                    "required": ["nome", "localizacao_na_cena", "caracteristicas"]
                }
            },
            "pessoas_adjacentes_e_entorno": {"type": "STRING"},
            "pontos_atencao": {"type": "ARRAY", "items": {"type": "STRING"}},
            "relato_detalhado": {"type": "STRING"}
        },
        "required": [
            "resumo_tecnico",
            "nivel_risco",
            "dejeto_pet_detectado",
            "xixi_ou_urina_detectado",
            "coco_ou_fezes_detectado",
            "dejetos_pet",
            "pessoas",
            "objetos_e_elementos",
            "pessoas_adjacentes_e_entorno",
            "relato_detalhado"
        ]
    }


def _prompt_condominio_pets() -> str:
    return (
        "Voce e o modulo de inspecao visual do GUARDIAO_CONDOMINIOS para administracao e sindicatura. "
        "Analise exclusivamente o contexto condominial (ignore o nome do arquivo e nao use termos de seguranca publica). "
        "Prioridade maxima: identificar dejetos ou residuos de pets em pisos, calcadas, gramados, corredores ou areas comuns, "
        "identificando expressamente xixi/urina (mancha, umidade ou brilho no piso) e coco/fezes (residuo solido no piso, gramado ou area comum), "
        "indicando tipo_residuo, localizacao_no_piso_ou_area, risco_acidente_ou_higiene (escorregao, queda, higiene/sanitizacao), "
        "vinculo_condutor_ou_unidade (apenas se visualmente observavel) e caixa_normalizada_1000 [ymin, xmin, ymax, xmax] de 0 a 1000. "
        "Liste tambem pessoas (morador, agregado, visitante ou funcionario), pets, bicicletas/patinetes quando presentes, "
        "demais objetos e o entorno/pessoas adjacentes com objetividade."
    )


def analisar_dejetos_pet_payload(parsed: dict, info: dict) -> dict:
    p_dict = parsed if isinstance(parsed, dict) else {}
    dejetos = p_dict.get("dejetos_pet") if isinstance(p_dict.get("dejetos_pet"), list) else []
    xixi_flag = bool(p_dict.get("xixi_ou_urina_detectado", False))
    coco_flag = bool(p_dict.get("coco_ou_fezes_detectado", False))

    for item in dejetos:
        if isinstance(item, dict):
            tr = str(item.get("tipo_residuo") or "").lower()
            if any(k in tr for k in ("xixi", "urina", "liquido", "mancha", "umidade")):
                xixi_flag = True
            if any(k in tr for k in ("coco", "fezes", "solido", "residuo")):
                coco_flag = True

    detectado = bool(p_dict.get("dejeto_pet_detectado", False) or xixi_flag or coco_flag or len(dejetos) > 0)
    resumo = sanitizar_texto_operacional(p_dict.get("resumo_tecnico") or p_dict.get("relato_detalhado") or "Inspecao condominial concluida")
    return {
        "modulo_condominio": "GUARDIAO_CONDOMINIOS",
        "dejeto_pet_detectado": detectado,
        "xixi_ou_urina_detectado": xixi_flag,
        "coco_ou_fezes_detectado": coco_flag,
        "quantidade_dejetos": len(dejetos),
        "dejetos_pet": dejetos,
        "nivel_risco": p_dict.get("nivel_risco") or ("ATENCAO_ELEVADA" if detectado else "NORMAL"),
        "sintese_operacional": resumo,
        "arquivo_origem": str((info or {}).get("arquivo") or "")
    }


def consolidar_inspecao_condominio_pets(
    parsed: dict,
    info: dict,
    camera_id: str = "CAM-COND-01",
    local_area: str = "Area Comum do Condominio",
    ciclo: int = 1
) -> dict:
    base = analisar_dejetos_pet_payload(parsed if isinstance(parsed, dict) else {}, info)
    quadro = montar_quadro_tempo_real_condominio(
        camera_id=camera_id,
        local_area=local_area,
        ciclo=ciclo,
        detalhe_cena=base.get("sintese_operacional", "")
    )
    base["quadro_tempo_real"] = quadro
    base["resumo_quadro_condominio"] = quadro["resumo_quadro"]
    return base
'''

if "def consolidar_inspecao_condominio_pets(" not in txt:
    alvo = "def _analisar_imagem_sync("
    pos = txt.find(alvo)
    if pos != -1:
        txt = txt[:pos] + bloco_condominio + "\n\n" + txt[pos:]

txt = txt.replace("_schema_padrao()", "_schema_condominio_pets()")
txt = txt.replace("_prompt_padrao()", "_prompt_condominio_pets()")

p.write_text(txt, encoding="utf-8")
py_compile.compile(str(p), doraise=True)
print("OK_APLICADO_NO_APP_CONDOMINIO")
