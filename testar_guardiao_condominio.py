import inspect, app

print("TEM_SCHEMA:", hasattr(app, "_schema_condominio_pets"))
print("TEM_PROMPT:", hasattr(app, "_prompt_condominio_pets"))
print("TEM_QUADRO:", hasattr(app, "montar_quadro_tempo_real_condominio"))
print("TEM_CONSOLIDAR:", hasattr(app, "consolidar_inspecao_condominio_pets"))

if hasattr(app, "montar_quadro_tempo_real_condominio"):
    q = app.montar_quadro_tempo_real_condominio("CAM-COND-02", "Hall Social / Piso", 1, "Teste xixi e coco")
    print("QUADRO:", q)

if hasattr(app, "consolidar_inspecao_condominio_pets"):
    fake_parsed = {
        "resumo_tecnico": "Simulacao de teste em area comum",
        "nivel_risco": "ATENCAO_ELEVADA",
        "dejeto_pet_detectado": True,
        "xixi_ou_urina_detectado": True,
        "coco_ou_fezes_detectado": True,
        "dejetos_pet": [
            {
                "tipo_residuo": "xixi / mancha umida no piso",
                "localizacao_no_piso_ou_area": "Piso proximo ao elevador",
                "risco_acidente_ou_higiene": "Risco de escorregao e higienizacao",
                "vinculo_condutor_ou_unidade": "Nao identificado visualmente",
                "caixa_normalizada_1000": [620, 310, 710, 440]
            },
            {
                "tipo_residuo": "coco / residuo solido",
                "localizacao_no_piso_ou_area": "Cantinho do piso proximo ao jardim",
                "risco_acidente_ou_higiene": "Higiene e contaminacao",
                "vinculo_condutor_ou_unidade": "Nao identificado visualmente",
                "caixa_normalizada_1000": [730, 480, 790, 560]
            }
        ],
        "pessoas": [],
        "objetos_e_elementos": [],
        "pessoas_adjacentes_e_entorno": "Corredor vazio no instante do quadro",
        "pontos_atencao": ["Acionar limpeza imediata"],
        "relato_detalhado": "Identificados indicios de xixi e coco em teste simulado."
    }
    res = app.consolidar_inspecao_condominio_pets(fake_parsed, {"arquivo": "teste_condominio.jpg"}, "CAM-COND-02", "Hall Social", 1)
    print("XIXI:", res.get("xixi_ou_urina_detectado"), "| COCO:", res.get("coco_ou_fezes_detectado"))
    print("RESUMO_QUADRO:", res.get("resumo_quadro_condominio"))

src = inspect.getsource(app.analisar_imagem_ia)
print("USANDO_SCHEMA_COND:", "_schema_condominio_pets()" in src)
print("USANDO_PROMPT_COND:", "_prompt_condominio_pets()" in src)
print("USANDO_CONSOLIDAR:", "consolidar_inspecao_condominio_pets(" in src)
