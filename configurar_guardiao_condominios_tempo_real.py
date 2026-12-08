import pathlib, py_compile

p = pathlib.Path("app.py")
txt = p.read_text(encoding="utf-8", errors="ignore")

bloco_tempo_real = '''def montar_quadro_tempo_real_condominio(camera_id: str, local_area: str, ciclo: int, detalhe_cena: str) -> dict:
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
'''

if "def montar_quadro_tempo_real_condominio(" not in txt:
    alvo = "def analisar_dejetos_pet_payload("
    pos = txt.find(alvo)
    if pos != -1:
        txt = txt[:pos] + bloco_tempo_real + "\n\n" + txt[pos:]

if "def _schema_condominio_pets(" in txt and "xixi_ou_urina_detectado" not in txt:
    txt = txt.replace(
        '"dejeto_pet_detectado": {"type": "BOOLEAN"},',
        '"dejeto_pet_detectado": {"type": "BOOLEAN"},\n            "xixi_ou_urina_detectado": {"type": "BOOLEAN"},\n            "coco_ou_fezes_detectado": {"type": "BOOLEAN"},'
    )
    txt = txt.replace(
        "indicando tipo_residuo, localizacao_no_piso_ou_area, risco_acidente_ou_higiene (ex.: escorregao, queda, higiene),",
        "identificando expressamente xixi/urina (mancha, umidade ou brilho no piso) e coco/fezes (residuo solido no piso, gramado ou area comum), indicando tipo_residuo, localizacao_no_piso_ou_area, risco_acidente_ou_higiene (escorregao, queda, higiene/sanitizacao),"
    )

p.write_text(txt, encoding="utf-8")
py_compile.compile(str(p), doraise=True)
print("OK_CONDOMINIO_TEMPO_REAL_XIXI_COCO")
