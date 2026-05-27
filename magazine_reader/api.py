import os
import re
import json
import queue
import asyncio
from pathlib import Path
from fastapi import FastAPI, UploadFile, File, BackgroundTasks, HTTPException
from fastapi.responses import FileResponse
from fastapi.middleware.cors import CORSMiddleware
from loguru import logger

from magazine_reader.jobs import job_store, JobStatus

# Regex patterns to extract MinerU pipeline progress from log messages
_RE_LAYOUT = re.compile(r'Processing pages:\s+(\d+)%')
_RE_OCR    = re.compile(r'OCR-rec Predict:\s+(\d+)%')


_ALLOWED_SUFFIXES = {".pdf", ".png", ".jpg", ".jpeg"}


def _split_markdown_pages(text: str, chars_per_page: int = 2500) -> list[str]:
    """Split markdown into page-sized chunks at paragraph (double-newline) boundaries."""
    paragraphs = re.split(r'\n\n', text)
    pages: list[str] = []
    current: list[str] = []
    current_len = 0
    for para in paragraphs:
        if current_len + len(para) > chars_per_page and current:
            pages.append('\n\n'.join(current))
            current, current_len = [para], len(para)
        else:
            current.append(para)
            current_len += len(para)
    if current:
        pages.append('\n\n'.join(current))
    return [p for p in pages if p.strip()]


def _restore_completed_jobs(work_dir: str) -> None:
    """On startup, reload any completed jobs saved to disk."""
    for result_file in Path(work_dir).rglob("result.json"):
        try:
            data = json.loads(result_file.read_text(encoding="utf-8"))
            task_id = data["task_id"]
            if not job_store.get(task_id):
                job = job_store.create(data["filename"], task_id=task_id)
                job_store.update(
                    task_id,
                    status=JobStatus.DONE,
                    progress=100,
                    message="完成！（已恢复）",
                    output_dir=data["output_dir"],
                    en_markdown=data["en_markdown"],
                    zh_markdown=data["zh_markdown"],
                )
                logger.info(f"Restored completed job {task_id} ({data['filename']})")
        except Exception as e:
            logger.warning(f"Failed to restore job from {result_file}: {e}")


def create_app(work_dir: str = "/tmp/magazine_reader") -> FastAPI:
    app = FastAPI(title="Magazine Reader API")

    app.add_middleware(
        CORSMiddleware,
        allow_origins=["*"],
        allow_methods=["*"],
        allow_headers=["*"],
    )

    _restore_completed_jobs(work_dir)

    @app.post("/api/magazine/upload")
    async def upload(background_tasks: BackgroundTasks, file: UploadFile = File(...)):
        suffix = Path(file.filename or "").suffix.lower()
        if suffix not in _ALLOWED_SUFFIXES:
            raise HTTPException(400, f"Unsupported file type: {suffix}. Supported: PDF, PNG, JPG")

        job = job_store.create(file.filename)
        import datetime
        job._created_at = datetime.datetime.now().isoformat(timespec="seconds")
        _write_meta(work_dir, job)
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

    @app.get("/api/library")
    async def library():
        from magazine_reader.library import scan_library
        return scan_library(work_dir)

    return app


def _write_meta(work_dir: str, job) -> None:
    """Persist lightweight job metadata to {work_dir}/{task_id}/meta.json."""
    import datetime
    meta_dir = Path(work_dir) / job.task_id
    meta_dir.mkdir(parents=True, exist_ok=True)
    meta = {
        "task_id": job.task_id,
        "filename": job.filename,
        "status": job.status,
        "progress": job.progress,
        "message": job.message,
        "created_at": getattr(job, "_created_at",
                              datetime.datetime.now().isoformat(timespec="seconds")),
        "output_dir": job.output_dir or "",
        "error": job.error,
        "checkpoint_pages": job.checkpoint_pages,
    }
    (meta_dir / "meta.json").write_text(
        json.dumps(meta, ensure_ascii=False), encoding="utf-8"
    )


async def _run_parse_and_translate(
    task_id: str, filename: str, file_bytes: bytes, work_dir: str
) -> None:
    """Background task: parse with MinerU then translate to Chinese."""
    from mineru.cli.common import do_parse

    output_dir = os.path.join(work_dir, task_id)
    os.makedirs(output_dir, exist_ok=True)
    file_stem = Path(filename).stem
    loop = asyncio.get_event_loop()

    # Queue for passing MinerU log-based progress from the worker thread to the event loop
    progress_q: queue.Queue = queue.Queue()

    def _log_sink(message):
        text = message.record["message"]
        m = _RE_LAYOUT.search(text)
        if m:
            progress_q.put(("layout", int(m.group(1))))
            return
        m = _RE_OCR.search(text)
        if m:
            progress_q.put(("ocr", int(m.group(1))))

    try:
        job_store.update(
            task_id, status=JobStatus.PARSING, progress=10,
            message="正在加载 pipeline 模型...",
        )
        _write_meta(work_dir, job_store.get(task_id))

        # Coroutine that drains the progress queue and updates the job while do_parse runs
        async def _monitor_parsing(parse_future):
            while not parse_future.done():
                while not progress_q.empty():
                    step, pct = progress_q.get_nowait()
                    if step == "layout":
                        overall = 10 + int(pct * 0.25)   # 10 → 35 %
                        job_store.update(
                            task_id, progress=overall,
                            message=f"布局检测 (YOLO / pipeline)：{pct}%",
                        )
                        _write_meta(work_dir, job_store.get(task_id))
                    elif step == "ocr":
                        overall = 35 + int(pct * 0.15)   # 35 → 50 %
                        job_store.update(
                            task_id, progress=overall,
                            message=f"OCR 文字识别 (PaddleOCR)：{pct}%",
                        )
                        _write_meta(work_dir, job_store.get(task_id))
                await asyncio.sleep(0.3)

        sink_id = logger.add(_log_sink, format="{message}")
        try:
            parse_future = loop.run_in_executor(
                None,
                lambda: do_parse(
                    output_dir=output_dir,
                    pdf_file_names=[file_stem],
                    pdf_bytes_list=[file_bytes],
                    p_lang_list=["en"],
                    backend="pipeline",
                    formula_enable=False,
                    f_draw_layout_bbox=False,
                    f_draw_span_bbox=False,
                    f_dump_model_output=False,
                    f_dump_middle_json=False,
                ),
            )
            await asyncio.gather(parse_future, _monitor_parsing(parse_future))
        finally:
            logger.remove(sink_id)

        # Find generated markdown
        md_files = list(Path(output_dir).rglob(f"{file_stem}.md"))
        if not md_files:
            raise FileNotFoundError(f"No markdown generated for {filename}")

        md_path = md_files[0]
        en_markdown = md_path.read_text(encoding="utf-8")
        md_dir = str(md_path.parent)

        job_store.update(
            task_id,
            output_dir=md_dir,
            status=JobStatus.TRANSLATING,
            progress=55,
            message="解析完成，准备翻译...",
        )
        _write_meta(work_dir, job_store.get(task_id))

        from magazine_reader.translate import translate_markdown

        pages = _split_markdown_pages(en_markdown)
        total_pages = len(pages)
        zh_pages: list[str] = []

        for page_num, page_text in enumerate(pages, 1):
            zh_page = await loop.run_in_executor(
                None, lambda pt=page_text: translate_markdown(pt)
            )
            zh_pages.append(zh_page)
            pct = 55 + int(page_num / total_pages * 44)   # 55 → 99 %
            job_store.update(
                task_id, progress=pct,
                message=f"Google Translate 翻译中：第 {page_num}/{total_pages} 页",
                checkpoint_pages=page_num,
            )
            _write_meta(work_dir, job_store.get(task_id))

        zh_markdown = '\n\n'.join(zh_pages)

        en_fixed = _rewrite_image_paths(en_markdown, task_id)
        zh_fixed = _rewrite_image_paths(zh_markdown, task_id)

        # Persist results to disk so they survive server restarts
        result_path = Path(md_dir) / "result.json"
        result_path.write_text(
            json.dumps({
                "task_id": task_id,
                "filename": filename,
                "output_dir": md_dir,
                "en_markdown": en_fixed,
                "zh_markdown": zh_fixed,
            }, ensure_ascii=False),
            encoding="utf-8",
        )

        job_store.update(
            task_id,
            status=JobStatus.DONE,
            progress=100,
            message="完成！",
            en_markdown=en_fixed,
            zh_markdown=zh_fixed,
        )
        _write_meta(work_dir, job_store.get(task_id))

    except Exception as exc:
        logger.exception(f"Job {task_id} failed: {exc}")
        job_store.update(task_id, status=JobStatus.ERROR, error=str(exc))
        _write_meta(work_dir, job_store.get(task_id))


def _rewrite_image_paths(markdown: str, task_id: str) -> str:
    """Replace relative image paths with absolute API endpoints."""
    def replace(m: re.Match) -> str:
        alt = m.group(1)
        path = m.group(2)
        filename = Path(path).name
        return f"![{alt}](/api/magazine/images/{task_id}/{filename})"

    return re.sub(r"!\[([^\]]*)\]\(([^)]+)\)", replace, markdown)
