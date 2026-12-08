import inspect, app

for fn in ("api_estado", "api_registrar_evento", "home"):
    obj = getattr(app, fn, None)
    src = inspect.getsource(obj) if obj else ""
    print(f"{fn}_PRESENTE:", obj is not None, "| USA_ENRIQUECER:", "enriquecer_ocorrencia_condominio_api(" in src)

out = app.enriquecer_ocorrencia_condominio_api(
    {
        "camera_id": "CAM-COND-04",
        "local_area": "Corredor Bloco B",
        "dejetos_pet": [
            {"tipo_residuo": "xixi / mancha no piso"},
            {"tipo_residuo": "coco / fezes no piso"}
        ]
    },
    ciclo=3
)
print("XIXI:", out["xixi_ou_urina_detectado"], "| COCO:", out["coco_ou_fezes_detectado"])
print("RESUMO_QUADRO:", out["resumo_quadro_condominio"])
