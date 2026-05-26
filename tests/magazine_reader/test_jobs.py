import pytest
from magazine_reader.jobs import JobStore, JobStatus, Job


class TestJobStore:
    def setup_method(self):
        self.store = JobStore()

    def test_create_returns_job_with_unique_id(self):
        job1 = self.store.create("a.pdf")
        job2 = self.store.create("b.pdf")
        assert job1.task_id != job2.task_id

    def test_create_sets_pending_status(self):
        job = self.store.create("test.pdf")
        assert job.status == JobStatus.PENDING

    def test_create_stores_filename(self):
        job = self.store.create("magazine.pdf")
        assert job.filename == "magazine.pdf"

    def test_get_returns_created_job(self):
        job = self.store.create("test.pdf")
        fetched = self.store.get(job.task_id)
        assert fetched is job

    def test_get_missing_id_returns_none(self):
        assert self.store.get("nonexistent-id") is None

    def test_update_changes_status(self):
        job = self.store.create("test.pdf")
        self.store.update(job.task_id, status=JobStatus.DONE, progress=100)
        fetched = self.store.get(job.task_id)
        assert fetched.status == JobStatus.DONE
        assert fetched.progress == 100

    def test_update_missing_id_does_nothing(self):
        self.store.update("bad-id", status=JobStatus.DONE)  # should not raise

    def test_update_stores_markdown(self):
        job = self.store.create("test.pdf")
        self.store.update(job.task_id, en_markdown="# Hello", zh_markdown="# 你好")
        fetched = self.store.get(job.task_id)
        assert fetched.en_markdown == "# Hello"
        assert fetched.zh_markdown == "# 你好"
