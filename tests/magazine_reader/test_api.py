import pytest
from unittest.mock import patch
from httpx import AsyncClient, ASGITransport

from magazine_reader.api import create_app
from magazine_reader.jobs import job_store, JobStatus


@pytest.fixture(autouse=True)
def reset_job_store():
    job_store._jobs.clear()
    yield
    job_store._jobs.clear()


@pytest.fixture
def app():
    return create_app(work_dir="/tmp/test_magazine_reader")


@pytest.mark.asyncio
async def test_upload_returns_task_id(app):
    pdf_bytes = b"%PDF-1.4 fake content"
    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url="http://test") as client:
        with patch("magazine_reader.api._run_parse_and_translate"):
            response = await client.post(
                "/api/magazine/upload",
                files={"file": ("test.pdf", pdf_bytes, "application/pdf")},
            )
    assert response.status_code == 200
    data = response.json()
    assert "task_id" in data
    assert data["status"] == "pending"


@pytest.mark.asyncio
async def test_upload_rejects_unsupported_format(app):
    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url="http://test") as client:
        response = await client.post(
            "/api/magazine/upload",
            files={"file": ("report.docx", b"content", "application/octet-stream")},
        )
    assert response.status_code == 400


@pytest.mark.asyncio
async def test_status_returns_job_state(app):
    job = job_store.create("test.pdf")
    job_store.update(job.task_id, status=JobStatus.PARSING, progress=20)

    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url="http://test") as client:
        response = await client.get(f"/api/magazine/status/{job.task_id}")

    assert response.status_code == 200
    data = response.json()
    assert data["status"] == "parsing"
    assert data["progress"] == 20


@pytest.mark.asyncio
async def test_status_404_for_unknown_task(app):
    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url="http://test") as client:
        response = await client.get("/api/magazine/status/nonexistent-id")
    assert response.status_code == 404


@pytest.mark.asyncio
async def test_result_returns_markdown_when_done(app):
    job = job_store.create("test.pdf")
    job_store.update(
        job.task_id,
        status=JobStatus.DONE,
        en_markdown="# Hello",
        zh_markdown="# 你好",
        output_dir="/tmp/fake",
    )

    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url="http://test") as client:
        response = await client.get(f"/api/magazine/result/{job.task_id}")

    assert response.status_code == 200
    data = response.json()
    assert data["en_markdown"] == "# Hello"
    assert data["zh_markdown"] == "# 你好"
    assert job.task_id in data["images_base_url"]


@pytest.mark.asyncio
async def test_result_400_when_not_done(app):
    job = job_store.create("test.pdf")
    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url="http://test") as client:
        response = await client.get(f"/api/magazine/result/{job.task_id}")
    assert response.status_code == 400
