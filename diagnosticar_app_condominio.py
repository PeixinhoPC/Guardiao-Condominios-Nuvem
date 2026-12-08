import pathlib, re

p = pathlib.Path("app.py")
txt = p.read_text(encoding="utf-8", errors="ignore")

print("TEM_def_schema:", "def _schema_condominio_pets(" in txt)
print("TEM_def_prompt:", "def _prompt_condominio_pets(" in txt)
print("TEM_def_quadro:", "def montar_quadro_tempo_real_condominio(" in txt)
print("TEM_def_consolidar:", "def consolidar_inspecao_condominio_pets(" in txt)
print("TEM_analisar_dejetos_pet_payload:", "analisar_dejetos_pet_payload" in txt)
print("TEM_analisar_imagem_ia:", "analisar_imagem_ia" in txt)

defs = re.findall(r"^(?:async\s+)?def\s+[a-zA-Z0-9_]+\s*\(", txt, flags=re.M)
print("TOTAL_DEFS:", len(defs))
print("PRIMEIRAS_DEFS:", defs[:15])
print("ULTIMAS_DEFS:", defs[-15:])
