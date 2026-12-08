import inspect, app

print("TEM_CONSOLIDAR_NO_APP:", hasattr(app, "consolidar_inspecao_condominio_pets"))
src = inspect.getsource(app._montar_e_salvar_ocorrencia)
print("CHAMANDO_CONSOLIDAR_EM_MONTAR_OCORRENCIA:", "consolidar_inspecao_condominio_pets(" in src)
