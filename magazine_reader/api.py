import os
import re
import asyncio
from pathlib import Path
from fastapi import FastAPI, UploadFile, File, BackgroundTasks, HTTPException
from fastapi.responses import FileResponse
from fastapi.middleware.cors import CORSMiddleware
from loguru import logger

from magazine_reader.jobs import job_store, JobStatus


_ALLOWED_SUFFIXES = {".pdf", ".png", ".jpg", ".jpeg"}


def create_app(work_dir: str = "/tmp/magazine_reader") -> FastAPI:
    app = FastAPI(title="Magazine Reader API")

    app.add_middleware(
        CORSMiddleware,
        allow_origins=["*"],
        allow_methods=["*"],
        allow_headers=["*"],
    )

    @app.post("/api/magazine/upload")
    async def upload(background_tasks: BackgroundTasks, file: UploadFile = File(...)):
        suffix = Path(file.filename or "").suffix.lower()
        if suffix not in _ALLOWED_SUFFIXES:
            raise HTTPException(400, f"Unsupported file type: {suffix}. Supported: PDF, PNG, JPG")

        job = job_store.create(file.filename)
        file_bytes = await file.read()
        background_tasks.add_task(
            _run_parse_and_translate, job.task_id, file.filename, file_bytes, work_dir
        )
        return {"task_id": job.task_id, "status": "pending"}

    @app.get("/api/magazine/status/{task_id}")
    async def status(task_id: str):
        job = job_store.get(task_id)
        if not job:
            raise HTTPException(404, "Task not found")
        return {
            "task_id": job.task_id,
            "status": job.status,
            "progress": job.progress,
            "message": job.message,
            "error": job.error,
        }

    @app.get("/api/magazine/result/{task_id}")
    async def result(task_id: str):
        job = job_store.get(task_id)
        if not job:
            raise HTTPException(404, "Task not found")
        if job.status != JobStatus.DONE:
            raise HTTPException(400, f"Job not complete yet: {job.status}")
        return {
            "task_id": job.task_id,
            "filename": job.filename,
            "en_markdown": job.en_markdown,
            "zh_markdown": job.zh_markdown,
            "images_base_url": f"/api/magazine/images/{job.task_id}/",
        }

    @app.get("/api/magazine/images/{task_id}/{filename:path}")
    async def serve_image(task_id: str, filename: str):
        job = job_store.get(task_id)
        if not job or not job.output_dir:
            raise HTTPException(404, "Task not found")
        image_path = Path(job.output_dir) / "images" / filename
        if not image_path.exists():
            raise HTTPException(404, "Image not found")
        return FileResponse(str(image_path))

    return app


async def _run_parse_and_translate(
    task_id: str, filename: str, file_bytes: bytes, work_dir: str
) -> None:
    """Background task: parse with MinerU then translate to Chinese."""
    from mineru.cli.common import aio_do_parse

    output_dir = os.path.join(work_dir, task_id)
    os.makedirs(output_dir, exist_ok=True)
    file_stem = Path(filename).stem

    try:
        job_store.update(task_id, status=JobStatus.PARSING, progress=10, message="正在解析文档...")

        await aio_do_parse(
            output_dir=output_dir,
            pdf_file_names=[file_stem],
            pdf_bytes_list=[file_bytes],
            p_lang_list=["en"],
            backend="hybrid-auto-engine",
            f_draw_layout_bbox=False,
            f_draw_span_bbox=False,
            f_dump_model_output=False,
            f_dump_middle_json=False,
        )

        # Find generated markdown (glob to be backend-agnostic)
        md_files = list(Path(output_dir).rglob(f"{file_stem}.md"))
        if not md_files:
            raise FileNotFoundError(f"No markdown generated for {filename}")

        md_path = md_files[0]
        en_markdown = md_path.read_text(encoding="utf-8")
        md_dir = str(md_path.parent)

        job_store.update(
            task_id,
            output_dir=md_dir,
            progress=50,
            message="解析完成，开始翻译...",
        )

        from magazine_reader.translate import translate_markdown

        job_store.update(task_id, status=JobStatus.TRANSLATING, progress=60)
        zh_markdown = await asyncio.get_event_loop().run_in_executor(
            None, lambda: translate_markdown(en_markdown)
        )

        en_fixed = _rewrite_image_paths(en_markdown, task_id)
        zh_fixed = _rewrite_image_paths(zh_markdown, task_id)

        job_store.update(
            task_id,
            status=JobStatus.DONE,
            progress=100,
            message="完成！",
            en_markdown=en_fixed,
            zh_markdown=zh_fixed,
        )

    except Exception as exc:
        logger.exception(f"Job {task_id} failed: {exc}")
        job_store.update(task_id, status=JobStatus.ERROR, error=str(exc))


def _rewrite_image_paths(markdown: str, task_id: str) -> str:
    """Replace relative image paths with absolute API endpoints."""
    def replace(m: re.Match) -> str:
        alt = m.group(1)
        path = m.group(2)
        filename = Path(path).name
        return f"![{alt}](/api/magazine/images/{task_id}/{filename})"

    return re.sub(r"!\[([^\]]*)\]\(([^)]+)\)", replace, markdown)
