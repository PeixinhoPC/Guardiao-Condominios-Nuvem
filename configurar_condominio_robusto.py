import pathlib, py_compile

p = pathlib.Path("app.py")
txt = p.read_text(encoding="utf-8", errors="ignore")

if "def _schema_condominio_pets(" not in txt:
    schema_bloco = '''def _schema_condominio_pets() -> dict:
    return {
        "type": "OBJECT",
        "properties": {
            "resumo_tecnico": {"type": "STRING"},
            "nivel_risco": {
                "type": "STRING",
                "enum": ["NORMAL", "OBSERVACAO", "ATENCAO_ELEVADA", "ALTO_RISCO"]
            },
            "dejeto_pet_detectado": {"type": "BOOLEAN"},
            "xixi_ou_urina_detectado": {"type": "BOOLEAN"},
            "coco_ou_fezes_detectado": {"type": "BOOLEAN"},
            "dejetos_pet": {
                "type": "ARRAY",
                "items": {
                    "type": "OBJECT",
                    "properties": {
                        "tipo_residuo": {"type": "STRING"},
                        "localizacao_no_piso_ou_area": {"type": "STRING"},
                        "risco_acidente_ou_higiene": {"type": "STRING"},
                        "vinculo_condutor_ou_unidade": {"type": "STRING"},
                        "caixa_normalizada_1000": {
                            "type": "ARRAY",
                            "items": {"type": "INTEGER"}
                        }
                    },
                    "required": [
                        "tipo_residuo",
                        "localizacao_no_piso_ou_area",
                        "risco_acidente_ou_higiene",
                        "vinculo_condutor_ou_unidade",
                        "caixa_normalizada_1000"
                    ]
                }
            },
            "pessoas": {
                "type": "ARRAY",
                "items": {
                    "type": "OBJECT",
                    "properties": {
                        "identificador": {"type": "STRING"},
                        "papel_condominio": {"type": "STRING"},
                        "sexo_aparente": {"type": "STRING"},
                        "vestimenta": {"type": "STRING"},
                        "postura_e_acao": {"type": "STRING"},
                        "vinculo_com_pet_ou_unidade": {"type": "STRING"}
                    },
                    "required": [
                        "identificador",
                        "papel_condominio",
                        "sexo_aparente",
                        "vestimenta",
                        "postura_e_acao",
                        "vinculo_com_pet_ou_unidade"
                    ]
                }
            },
            "objetos_e_elementos": {
                "type": "ARRAY",
                "items": {
                    "type": "OBJECT",
                    "properties": {
                        "nome": {"type": "STRING"},
                        "localizacao_na_cena": {"type": "STRING"},
                        "caracteristicas": {"type": "STRING"}
                    },
                    "required": ["nome", "localizacao_na_cena", "caracteristicas"]
                }
            },
            "pessoas_adjacentes_e_entorno": {"type": "STRING"},
            "pontos_atencao": {"type": "ARRAY", "items": {"type": "STRING"}},
            "relato_detalhado": {"type": "STRING"}
        },
        "required": [
            "resumo_tecnico",
            "nivel_risco",
            "dejeto_pet_detectado",
            "xixi_ou_urina_detectado",
            "coco_ou_fezes_detectado",
            "dejetos_pet",
            "pessoas",
            "objetos_e_elementos",
            "pessoas_adjacentes_e_entorno",
            "relato_detalhado"
        ]
    }


def _prompt_condominio_pets() -> str:
    return (
        "Voce e o modulo de inspecao visual do GUARDIAO_CONDOMINIOS para administracao e sindicatura. "
        "Analise exclusivamente o contexto condominial (ignore o nome do arquivo e nao use termos de seguranca publica). "
        "Prioridade maxima: identificar dejetos ou residuos de pets em pisos, calcadas, gramados, corredores ou areas comuns, "
        "identificando expressamente xixi/urina (mancha, umidade ou brilho no piso) e coco/fezes (residuo solido no piso, gramado ou area comum), "
        "indicando tipo_residuo, localizacao_no_piso_ou_area, risco_acidente_ou_higiene (escorregao, queda, higiene/sanitizacao), "
        "vinculo_condutor_ou_unidade (apenas se visualmente observavel) e caixa_normalizada_1000 [ymin, xmin, ymax, xmax] de 0 a 1000. "
        "Liste tambem pessoas (morador, agregado, visitante ou funcionario), pets, bicicletas/patinetes quando presentes, "
        "demais objetos e o entorno/pessoas adjacentes com objetividade."
    )
'''
    alvo = "def analisar_dejetos_pet_payload("
    if alvo in txt:
        pos = txt.find(alvo)
        txt = txt[:pos] + schema_bloco + "\n\n" + txt[pos:]

p.write_text(txt, encoding="utf-8")
py_compile.compile(str(p), doraise=True)
print("OK_CONDOMINIO_ROBUSTO")
