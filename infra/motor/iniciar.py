"""Configura o MoneyPrinterTurbo pelo ambiente e o inicia. Roda dentro do contêiner dele."""

import os
import shutil

import toml

config = toml.load("config.example.toml")
config["listen_host"] = "0.0.0.0"
# Abaixo de WARNING, o motor escreve o roteiro inteiro no log.
config["log_level"] = "WARNING"
config["app"].update(
    api_key=os.environ["MOTOR_KEY"],
    max_concurrent_tasks=1,
)
config["chatterbox"].update(base_url="http://api:8000/motor/v1", api_key=os.environ["MOTOR_KEY"])
with open("config.toml", "w", encoding="utf-8") as file:
    toml.dump(config, file)

# As tarefas do motor vivem na memória dele: ao reiniciar, os arquivos são só sobras.
# As cenas, em storage/local_videos, são um volume só de leitura e ficam.
shutil.rmtree("storage", ignore_errors=True)
os.execvp("python3", ["python3", "main.py"])
