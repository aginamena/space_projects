from services.clients import processes_client
from core.database import Database

class ProcessingService:
    def __init__(self, api=None, db=None):
        self.api = api or processes_client()
        self.db = db or Database()

    def list_processes(self):
        return self.api.list_processes()

    def inspect_inputs(self, process_id):
        return self.api.print_process_inputs(process_id)

    def poll(self, job_id, interval=30, timeout=600):
        result = self.api.poll_job_status(job_id, interval=interval, timeout=timeout)
        self.db.save_job(job_id, None, result, {"status": str(result)})
        return result

    def download_results(self, job_id, folder):
        result = self.api.download_job_results(job_id, out_dir=str(folder))
        self.db.save_job(job_id, None, "results_downloaded", {"files": result})
        return result
