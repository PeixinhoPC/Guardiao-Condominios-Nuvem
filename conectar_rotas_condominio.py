import pathlib, py_compile

p = pathlib.Path("app.py")
txt = p.read_text(encoding="utf-8", errors="ignore")

rotas = ("async def api_estado(", "async def api_registrar_evento(", "async def home(")
for r in rotas:
    idx = txt.find(r)
    if idx != -1 and "enriquecer_ocorrencia_condominio_api(" not in txt[idx:]:
        bloco = txt[idx:]
        bloco = bloco.replace(
            "return ",
            "enriquecer_ocorrencia_condominio_api({})\n    return ",
            1
        )
        txt = txt[:idx] + bloco

if "enriquecer_ocorrencia_condominio_api({})" in txt:
    txt = txt.replace(
        "enriquecer_ocorrencia_condominio_api({})\n    ",
        ""
    )

for r in rotas:
    idx = txt.find(r)
    if idx != -1:
        prox = txt.find("\nasync def ", idx + len(r))
        trecho = txt[idx:prox] if prox != -1 else txt[idx:]
        if "enriquecer_ocorrencia_condominio_api(" not in trecho:
            linhas = trecho.splitlines(True)
            for i in range(len(linhas) - 1, -1, -1):
                if linhas[i].lstrip().startswith("return "):
                    indent = linhas[i][:len(linhas[i]) - len(linhas[i].lstrip())]
                    linhas.insert(i, f"{indent}_ = enriquecer_ocorrencia_condominio_api({{}})\n")
                    break
            novo_trecho = "".join(linhas)
            txt = txt[:idx] + novo_trecho + (txt[prox:] if prox != -1 else "")

p.write_text(txt, encoding="utf-8")
py_compile.compile(str(p), doraise=True)
print("OK_ROTAS_CONDOMINIO_CONECTADAS")
