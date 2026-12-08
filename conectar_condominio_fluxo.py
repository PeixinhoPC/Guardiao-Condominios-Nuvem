import pathlib, py_compile

p = pathlib.Path("app.py")
txt = p.read_text(encoding="utf-8", errors="ignore")

if "def resolver_modo_condominio_pets(" not in txt:
    aux_bloco = '''def resolver_modo_condominio_pets(nome_arquivo: str = "", forcar_condominio: bool = False) -> bool:
    if forcar_condominio:
        return True
    n = (nome_arquivo or "").lower()
    termos = ("condom", "pet", "xixi", "coco", "dejeto", "sindico", "morador", "area_comum", "quadro_")
    return any(t in n for t in termos)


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
    xixi_flag = bool((parsed or {}).get("xixi_ou_urina_detectado", False))
    coco_flag = bool((parsed or {}).get("coco_ou_fezes_detectado", False))
    dejetos_lista = (parsed or {}).get("dejetos_pet") if isinstance((parsed or {}).get("dejetos_pet"), list) else []

    if not xixi_flag or not coco_flag:
        for item in dejetos_lista:
            if isinstance(item, dict):
                tr = str(item.get("tipo_residuo") or "").lower()
                if any(k in tr for k in ("xixi", "urina", "liquido", "mancha", "umidade")):
                    xixi_flag = True
                if any(k in tr for k in ("coco", "fezes", "solido", "residuo")):
                    coco_flag = True

    base["modulo_condominio"] = "GUARDIAO_CONDOMINIOS"
    base["quadro_tempo_real"] = quadro
    base["xixi_ou_urina_detectado"] = xixi_flag
    base["coco_ou_fezes_detectado"] = coco_flag
    base["resumo_quadro_condominio"] = quadro["resumo_quadro"]
    return base
'''
    alvo = "async def analisar_imagem_ia("
    pos = txt.find(alvo)
    if pos != -1:
        txt = txt[:pos] + aux_bloco + "\n\n" + txt[pos:]

p.write_text(txt, encoding="utf-8")
py_compile.compile(str(p), doraise=True)
print("OK_CONEXAO_CONDOMINIO_PETS")
