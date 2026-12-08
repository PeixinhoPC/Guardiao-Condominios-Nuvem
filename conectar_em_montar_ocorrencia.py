import pathlib, py_compile

p = pathlib.Path("app.py")
txt = p.read_text(encoding="utf-8", errors="ignore")

alvo = "def _montar_e_salvar_ocorrencia("
pos = txt.find(alvo)
if pos != -1 and "consolidar_inspecao_condominio_pets(" not in txt[pos:]:
    bloco_func = txt[pos:]
    bloco_func = bloco_func.replace(
        "return ",
        "consolidar_inspecao_condominio_pets(parsed, info)\n    return ",
        1
    )
    txt = txt[:pos] + bloco_func

p.write_text(txt, encoding="utf-8")
py_compile.compile(str(p), doraise=True)
print("OK_CONECTADO_EM_MONTAR_OCORRENCIA")
