import inspect, app

print("TEM_CONSOLIDAR:", hasattr(app, "consolidar_inspecao_condominio_pets"))
print("TEM_QUADRO:", hasattr(app, "montar_quadro_tempo_real_condominio"))
print("TEM_ANALISAR_DEJETOS:", hasattr(app, "analisar_dejetos_pet_payload"))

fake_parsed = {
    "resumo_tecnico": "Simulacao de inspeccao em area comum com residuo de pet",
    "nivel_risco": "ATENCAO_ELEVADA",
    "dejeto_pet_detectado": True,
    "xixi_ou_urina_detectado": True,
    "coco_ou_fezes_detectado": True,
    "dejetos_pet": [
        {
            "tipo_residuo": "xixi / mancha umida no piso",
            "localizacao_no_piso_ou_area": "Piso do hall proximo ao elevador",
            "risco_acidente_ou_higiene": "Risco de escorregao e higienizacao",
            "vinculo_condutor_ou_unidade": "Nao identificado visualmente",
            "caixa_normalizada_1000": [610, 300, 705, 430]
        },
        {
            "tipo_residuo": "coco / residuo solido",
            "localizacao_no_piso_ou_area": "Cantinho do piso proximo ao jardim",
            "risco_acidente_ou_higiene": "Higiene e sanitizacao",
            "vinculo_condutor_ou_unidade": "Nao identificado visualmente",
            "caixa_normalizada_1000": [725, 470, 795, 565]
        }
    ],
    "pessoas": [],
    "objetos_e_elementos": [],
    "pessoas_adjacentes_e_entorno": "Area comum sem circulacao imediata no quadro",
    "pontos_atencao": ["Acionar equipe de limpeza e higienizacao"],
    "relato_detalhado": "Identificados indicios de xixi e coco na simulacao."
}

saida = app.consolidar_inspecao_condominio_pets(
    fake_parsed,
    {"arquivo": "quadro_simulado_condominio.jpg"},
    camera_id="CAM-COND-03",
    local_area="Hall Social / Piso",
    ciclo=2
)
print("MODULO:", saida.get("modulo_condominio"))
print("XIXI:", saida.get("xixi_ou_urina_detectado"), "| COCO:", saida.get("coco_ou_fezes_detectado"))
print("QTD_DEJETOS:", saida.get("quantidade_dejetos"))
print("QUADRO:", saida.get("quadro_tempo_real"))
print("RESUMO_QUADRO:", saida.get("resumo_quadro_condominio"))
