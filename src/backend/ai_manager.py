"""Le téléchargement de son cerveau : un modèle gratuit, demandé au serveur Ollama de ce PC."""

import json

import requests


class AIManager:
    """Ce que l'application demande à Ollama en dehors de ses pensées : télécharger un modèle."""

    def __init__(self):
        self.ollama_url = "http://localhost:11434"

    def download_model_stream(self, model_id: str, on_progress=None, on_status=None, should_stop=None) -> bool:
        """Télécharge un modèle Ollama en suivant sa progression. Le téléchargement repris continue où il en était."""
        with requests.post(
            f"{self.ollama_url}/api/pull",
            json={"model": model_id, "name": model_id, "stream": True},
            stream=True,
            timeout=(10, 7200),
        ) as response:
            if response.status_code != 200:
                raise RuntimeError(f"Ollama a répondu {response.status_code} : {response.text[:300]}")
            last_status = ""
            for raw in response.iter_lines(decode_unicode=True):
                if should_stop and should_stop():
                    response.close()
                    raise InterruptedError("Téléchargement annulé.")
                if not raw:
                    continue
                try:
                    event = json.loads(raw)
                except (TypeError, json.JSONDecodeError):
                    continue
                if event.get("error"):
                    raise RuntimeError(str(event["error"]))
                status = str(event.get("status") or "")
                if status and status != last_status:
                    last_status = status
                    if on_status:
                        on_status(status)
                completed = int(event.get("completed") or 0)
                total = int(event.get("total") or 0)
                if on_progress and (completed or total):
                    on_progress(completed, total)
        return True
