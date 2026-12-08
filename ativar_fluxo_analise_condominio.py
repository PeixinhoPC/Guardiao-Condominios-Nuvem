import pathlib, py_compile

p = pathlib.Path("app.py")
txt = p.read_text(encoding="utf-8", errors="ignore")

if "consolidar_inspecao_condominio_pets(" not in txt:
    alvo = "async def analisar_imagem_ia("
    idx = txt.find(alvo)
    if idx != -1:
        func_txt = txt[idx:]
        func_txt = func_txt.replace(
            "analisar_dejetos_pet_payload(",
            "consolidar_inspecao_condominio_pets("
        )
        txt = txt[:idx] + func_txt

p.write_text(txt, encoding="utf-8")
py_compile.compile(str(p), doraise=True)
print("OK_FLUXO_ATIVO_CONDOMINIO")
