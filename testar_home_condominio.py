import asyncio, app

async def main():
    resp = await app.home()
    html = resp.body.decode("utf-8", errors="ignore") if hasattr(resp, "body") else str(resp)
    print("HOME_STATUS:", getattr(resp, "status_code", "OK"))
    print("TEM_GUARDIAO_CONDOMINIO_CAMPOS:", "GUARDIAO_CONDOMINIO_CAMPOS" in html)
    print("TEM_XIXI_CAMPO:", "xixi_ou_urina_detectado" in html)
    print("TEM_COCO_CAMPO:", "coco_ou_fezes_detectado" in html)
    print("TEM_RESUMO_QUADRO:", "resumo_quadro_condominio" in html)

asyncio.run(main())
