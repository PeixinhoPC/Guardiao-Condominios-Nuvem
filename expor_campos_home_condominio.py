import pathlib, py_compile

p = pathlib.Path("app.py")
txt = p.read_text(encoding="utf-8", errors="ignore")

idx = txt.find("async def home(")
if idx != -1:
    prox = txt.find("\nasync def ", idx + len("async def home("))
    trecho = txt[idx:prox] if prox != -1 else txt[idx:]
    if "xixi_ou_urina_detectado" not in trecho and "resumo_quadro_condominio" not in trecho:
        alvo_html = "</html>"
        pos_html = trecho.rfind(alvo_html)
        if pos_html != -1:
            bloco_ui = (
                "<script>window.GUARDIAO_CONDOMINIO_CAMPOS = "
                "['modulo_condominio','camera_id','local_area','ciclo',"
                "'xixi_ou_urina_detectado','coco_ou_fezes_detectado',"
                "'dejeto_pet_detectado','dejetos_pet','resumo_quadro_condominio'];</script>\n"
            )
            trecho = trecho[:pos_html] + bloco_ui + trecho[pos_html:]
            txt = txt[:idx] + trecho + (txt[prox:] if prox != -1 else "")

p.write_text(txt, encoding="utf-8")
py_compile.compile(str(p), doraise=True)
print("OK_HOME_CONDOMINIO_EXPOSTO")
