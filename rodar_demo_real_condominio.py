import asyncio, json, app
from starlette.requests import Request

async def main():
    estado = await app.api_estado()
    print("ESTADO_STATUS:", estado.status_code)
    print("ESTADO_BODY:", json.loads(estado.body.decode("utf-8", errors="ignore")) if hasattr(estado, "body") else estado)

    payload = {
        "camera_id": "CAM-COND-03",
        "local_area": "Hall Social / Proximo ao Elevador",
        "ciclo": 1,
        "resumo_tecnico": "Demonstracao ao vivo para o sindico: xixi e coco de pet na area comum",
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
        "relato_detalhado": "Demonstracao ao vivo com xixi e coco de pet."
    }

    body_bytes = json.dumps(payload).encode("utf-8")
    scope = {
        "type": "http",
        "method": "POST",
        "path": "/api/registrar_evento",
        "headers": [(b"content-type", b"application/json")]
    }
    async def receive():
        return {"type": "http.request", "body": body_bytes, "more_body": False}

    req = Request(scope, receive)
    resp = await app.api_registrar_evento(req)
    print("EVENTO_STATUS:", getattr(resp, "status_code", "OK"))
    if hasattr(resp, "body"):
        print("EVENTO_BODY:", json.loads(resp.body.decode("utf-8", errors="ignore")))
    else:
        print("EVENTO_RESP:", resp)

asyncio.run(main())
