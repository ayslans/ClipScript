"""Configura o MoneyPrinterTurbo pelo ambiente e o inicia. Roda dentro do contêiner dele."""

import os
import shutil

import toml

config = toml.load("config.example.toml")
config["listen_host"] = "0.0.0.0"
config["app"].update(
    api_key=os.environ["MOTOR_KEY"],
    pexels_api_keys=[os.environ["PEXELS_API_KEY"]],
    video_source="pexels",
    subtitle_provider="whisper",
    max_concurrent_tasks=1,
)
config["whisper"].update(model_size="small", device="cpu", compute_type="int8", language="pt")
config["chatterbox"].update(base_url="http://api:8000/motor/v1", api_key=os.environ["MOTOR_KEY"])
with open("config.toml", "w", encoding="utf-8") as file:
    toml.dump(config, file)

# As tarefas do motor vivem na memória dele: ao reiniciar, os arquivos são só sobras.
shutil.rmtree("storage", ignore_errors=True)
os.execvp("python3", ["python3", "main.py"])
