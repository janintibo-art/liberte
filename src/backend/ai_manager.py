"""Le téléchargement de son cerveau : un modèle gratuit, demandé au serveur Ollama de ce PC."""

import json

import requests


# Ce qu'Ollama dit en anglais quand un téléchargement échoue, et ce que cela veut dire pour Tibo.
PANNES = (
    (("non-public", "not a public address"),
     "Un VPN ou un filtre de sites, NordVPN par exemple, se place entre Ollama et son serveur, et Ollama refuse de "
     "télécharger dans ces conditions. Mettez-le en pause le temps du téléchargement, puis remettez-le en marche."),
    (("no space left", "not enough space", "disk is full"),
     "Il n’y a plus assez de place sur le disque de ce PC."),
    (("newer version of ollama", "requires ollama"),
     "Ce cerveau demande une version plus récente d’Ollama : mettez Ollama à jour."),
    (("manifest: 401", "manifest: 404", "not available in the repository", "manifest: file does not exist"),
     "Ce cerveau n’est plus à son adresse : son auteur l’a sans doute retiré ou renommé."),
    (("no such host", "dial tcp", "tls handshake", "i/o timeout", "network is unreachable", "max retries exceeded",
      "connection reset", "no route to host", "context deadline exceeded"),
     "Ollama n’arrive pas à joindre son serveur : vérifiez la connexion Internet de ce PC."),
)


def expliquer(erreur):
    """L'erreur d'un téléchargement, dite en français et avec ce qu'il faut faire quand on la reconnaît."""
    if isinstance(erreur, requests.RequestException):
        return "Ollama ne répond plus sur ce PC : ouvrez-le depuis le menu Démarrer."
    texte = str(erreur)
    for signes, explication in PANNES:
        if any(signe in texte.lower() for signe in signes):
            return explication
    return texte.rstrip(". ") + ". Si le modèle est refusé, mettez Ollama à jour."


class AIManager:
    """Ce que l'application demande à Ollama en dehors de ses pensées : télécharger un modèle."""

    def __init__(self):
        self.ollama_url = "http://localhost:11434"

    def download_model_stream(self, model_id: str, on_progress=None, on_status=None, should_stop=None) -> bool:
        """Télécharge un modèle Ollama en suivant sa progression. Le téléchargement repris continue où il en était."""
        try:
            return self._telecharger(model_id, on_progress, on_status, should_stop)
        except InterruptedError:
            raise
        except Exception as erreur:
            raise RuntimeError(expliquer(erreur)) from erreur

    def _telecharger(self, model_id, on_progress, on_status, should_stop) -> bool:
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
