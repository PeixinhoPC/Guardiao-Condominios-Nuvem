import pathlib, py_compile

p = pathlib.Path("app.py")
txt = p.read_text(encoding="utf-8", errors="ignore")

alvo = "async def api_registrar_evento("
idx = txt.find(alvo)
if idx != -1:
    prox = txt.find("\nasync def ", idx + len(alvo))
    bloco = txt[idx:prox] if prox != -1 else txt[idx:]
    if "for k in (" not in bloco:
        linhas = bloco.splitlines(True)
        for i, l in enumerate(linhas):
            if "oc =" in l and "_montar_e_salvar_ocorrencia(" in "".join(linhas[i:i+6]):
                # acha o fim da chamada _montar_e_salvar_ocorrencia
                j = i
                depth = 0
                for k in range(i, len(linhas)):
                    depth += linhas[k].count("(") - linhas[k].count(")")
                    if depth <= 0 and k > i:
                        j = k + 1
                        break
                indent = linhas[i][:len(linhas[i]) - len(linhas[i].lstrip())]
                injecao = (
                    f"{indent}if isinstance(oc, dict) and isinstance(d, dict):\n"
                    f"{indent}    for _k in ('camera_id', 'local_area', 'ciclo', 'resumo_tecnico', 'nivel_risco', 'dejeto_pet_detectado', 'xixi_ou_urina_detectado', 'coco_ou_fezes_detectado', 'dejetos_pet', 'resumo_quadro_condominio'):\n"
                    f"{indent}        if _k in d and d[_k] is not None:\n"
                    f"{indent}            oc[_k] = d[_k]\n"
                    f"{indent}    oc = enriquecer_ocorrencia_condominio_api(oc, ciclo=int(d.get('ciclo') or 1))\n"
                )
                linhas.insert(j, injecao)
                break
        txt = txt[:idx] + "".join(linhas) + (txt[prox:] if prox != -1 else "")

p.write_text(txt, encoding="utf-8")
py_compile.compile(str(p), doraise=True)
print("OK_CAMPOS_APLICADOS_NO_EVENTO")
