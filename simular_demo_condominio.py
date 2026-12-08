import asyncio, inspect, app

async def rodar_simulacao():
    estado_antes = await app.api_estado() if inspect.iscoroutinefunction(app.api_estado) else app.api_estado()
    print("ESTADO_INICIAL_KEYS:", list(estado_antes.keys()) if isinstance(estado_antes, dict) else type(estado_antes))

    payload = {
        "camera_id": "CAM-COND-03",
        "local_area": "Hall Social / Proximo ao Elevador",
        "ciclo": 1,
        "resumo_tecnico": "Simulacao ao vivo para demonstracao ao sindico: xixi e coco de pet na area comum",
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
        "pessoas_adjacentes_e_entorno": "Area comum em simulacao de quadro continuo",
        "pontos_atencao": ["Acionar equipe de limpeza e higienizacao"],
        "relato_detalhado": "Simulacao de ocorrencia condominial com xixi e coco de pet."
    }

    sig = inspect.signature(app.api_registrar_evento)
    print("ASSINATURA_REGISTRAR_EVENTO:", sig)

    try:
        resp = await app.api_registrar_evento(payload) if inspect.iscoroutinefunction(app.api_registrar_evento) else app.api_registrar_evento(payload)
        print("RESPOSTA_EVENTO:", resp)
    except Exception as e:
        print("DETALHE_CHAMADA_DIRETA:", type(e).__name__, e)

    enriquecido = app.enriquecer_ocorrencia_condominio_api(payload, ciclo=1)
    print("XIXI:", enriquecido["xixi_ou_urina_detectado"], "| COCO:", enriquecido["coco_ou_fezes_detectado"])
    print("QUADRO_AO_VIVO:", enriquecido["resumo_quadro_condominio"])

asyncio.run(rodar_simulacao())
