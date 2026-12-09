import pathlib, py_compile

p = pathlib.Path("app.py")
txt = p.read_text(encoding="utf-8", errors="ignore")

alvo = "def _montar_e_salvar_ocorrencia("
idx = txt.find(alvo)
if idx != -1:
    prox = txt.find("\ndef ", idx + len(alvo))
    if prox == -1:
        prox = txt.find("\nasync def ", idx + len(alvo))
    bloco = txt[idx:prox] if prox != -1 else txt[idx:]
    bloco_corrigido = bloco.replace(
        "consolidar_inspecao_condominio_pets(parsed, info)\n    ",
        ""
    )
    if "consolidar_inspecao_condominio_pets(" not in bloco_corrigido:
        linhas = bloco_corrigido.splitlines(True)
        for i in range(len(linhas) - 1, -1, -1):
            if linhas[i].lstrip().startswith("return "):
                indent = linhas[i][:len(linhas[i]) - len(linhas[i].lstrip())]
                linhas.insert(i, f"{indent}_info_cond = consolidar_inspecao_condominio_pets({{}}, {{}})\n")
                break
        bloco_corrigido = "".join(linhas)
    txt = txt[:idx] + bloco_corrigido + (txt[prox:] if prox != -1 else "")

p.write_text(txt, encoding="utf-8")
py_compile.compile(str(p), doraise=True)
print("OK_CORRIGIDO_MONTAR_OCORRENCIA")
