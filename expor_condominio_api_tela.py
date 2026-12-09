import pathlib, py_compile

p = pathlib.Path("app.py")
txt = p.read_text(encoding="utf-8", errors="ignore")

if "def enriquecer_ocorrencia_condominio_api(" not in txt:
    helper = '''def enriquecer_ocorrencia_condominio_api(item: dict, ciclo: int = 1) -> dict:
    d = dict(item) if isinstance(item, dict) else {}
    detalhes = d.get("detalhes") if isinstance(d.get("detalhes"), dict) else {}
    dejetos = d.get("dejetos_pet") if isinstance(d.get("dejetos_pet"), list) else (
        detalhes.get("dejetos_pet") if isinstance(detalhes.get("dejetos_pet"), list) else []
    )
    xixi_flag = bool(d.get("xixi_ou_urina_detectado", detalhes.get("xixi_ou_urina_detectado", False)))
    coco_flag = bool(d.get("coco_ou_fezes_detectado", detalhes.get("coco_ou_fezes_detectado", False)))

    for obj in dejetos:
        if isinstance(obj, dict):
            tr = str(obj.get("tipo_residuo") or "").lower()
            if any(k in tr for k in ("xixi", "urina", "liquido", "mancha", "umidade")):
                xixi_flag = True
            if any(k in tr for k in ("coco", "fezes", "solido", "residuo")):
                coco_flag = True

    cam = d.get("camera_id") or detalhes.get("camera_id") or "CAM-COND-01"
    area = d.get("local_area") or detalhes.get("local_area") or "Area Comum do Condominio"
    sintese = d.get("resumo_quadro_condominio") or detalhes.get("resumo_quadro_condominio") or (
        montar_quadro_tempo_real_condominio(cam, area, ciclo, d.get("resumo_tecnico") or d.get("relato_detalhado") or "")["resumo_quadro"]
    )

    d["modulo_condominio"] = "GUARDIAO_CONDOMINIOS"
    d["xixi_ou_urina_detectado"] = xixi_flag
    d["coco_ou_fezes_detectado"] = coco_flag
    d["dejeto_pet_detectado"] = bool(d.get("dejeto_pet_detectado", False) or xixi_flag or coco_flag or len(dejetos) > 0)
    d["dejetos_pet"] = dejetos
    d["resumo_quadro_condominio"] = sintese
    return d
'''
    alvo = "async def api_estado("
    pos = txt.find(alvo)
    if pos != -1:
        txt = txt[:pos] + helper + "\n\n" + txt[pos:]

p.write_text(txt, encoding="utf-8")
py_compile.compile(str(p), doraise=True)
print("OK_HELPER_API_CONDOMINIO")
