"""Les tâches en arrière-plan : ce qui prend du temps ne fige jamais la fenêtre."""

from PyQt6.QtCore import QThread, pyqtSignal


class SafeThread(QThread):
    _alive: set = set()

    def __init__(self):
        super().__init__()
        SafeThread._alive.add(self)
        self.finished.connect(self._release)

    def _release(self):
        SafeThread._alive.discard(self)


class DownloadWorker(SafeThread):
    """Télécharge un modèle via Ollama avec progression et annulation."""
    progress = pyqtSignal(int, int)
    status = pyqtSignal(str)
    finished_ok = pyqtSignal(bool, str)

    def __init__(self, ai_manager, model_id):
        super().__init__()
        self.ai_manager = ai_manager
        self.model_id = model_id
        self._stop = False

    def stop(self):
        self._stop = True
        self.requestInterruption()

    def run(self):
        try:
            if hasattr(self.ai_manager, "download_model_stream"):
                self.ai_manager.download_model_stream(
                    self.model_id,
                    on_progress=lambda done, total: self.progress.emit(done, total),
                    on_status=self.status.emit,
                    should_stop=lambda: self._stop or self.isInterruptionRequested(),
                )
            else:
                self.ai_manager.download_model(self.model_id)
            self.finished_ok.emit(True, "")
        except InterruptedError:
            self.finished_ok.emit(False, "Téléchargement annulé.")
        except Exception as e:
            self.finished_ok.emit(False, str(e))


class FunctionWorker(SafeThread):
    done = pyqtSignal(bool, object)

    def __init__(self, func, *args):
        super().__init__()
        self.func = func
        self.args = args

    def run(self):
        try:
            self.done.emit(True, self.func(*self.args))
        except Exception as e:
            self.done.emit(False, str(e))


class CancellableFunctionWorker(SafeThread):
    done = pyqtSignal(bool, object)

    def __init__(self, func, *args, queue_label=""):
        super().__init__()
        self.func = func
        self.args = args
        self.queue_label = queue_label

    def stop(self):
        self.requestInterruption()

    def run(self):
        from src.backend import local_jobs
        token = None
        try:
            if self.queue_label and local_jobs.enabled():
                token = local_jobs.acquire(self.queue_label, self.isInterruptionRequested)
                if token is None:
                    raise InterruptedError("Création arrêtée avant son démarrage.")
            if self.isInterruptionRequested():
                raise InterruptedError("Création arrêtée avant son démarrage.")
            value = self.func(*self.args, should_stop=self.isInterruptionRequested)
            self.done.emit(True, value)
        except InterruptedError as error:
            self.done.emit(False, str(error) or "Création arrêtée.")
        except Exception as error:
            self.done.emit(False, str(error))
        finally:
            if token:
                local_jobs.release(token)
