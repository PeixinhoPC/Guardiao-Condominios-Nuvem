import pathlib, py_compile

p = pathlib.Path("app.py")
txt = p.read_text(encoding="utf-8", errors="ignore")

if "_schema_condominio_pets()" not in txt:
    alvo = "async def analisar_imagem_ia("
    idx = txt.find(alvo)
    if idx != -1:
        func_txt = txt[idx:]
        func_txt = func_txt.replace("_schema_padrao()", "_schema_condominio_pets()")
        func_txt = func_txt.replace("_prompt_padrao()", "_prompt_condominio_pets()")
        txt = txt[:idx] + func_txt

p.write_text(txt, encoding="utf-8")
py_compile.compile(str(p), doraise=True)
print("OK_SCHEMA_E_PROMPT_CONDOMINIO_ATIVOS")
