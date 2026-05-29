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


def _save_checkpoint(md_dir: str, total_pages: int, zh_pages: list[str]) -> None:
    """Write translated pages so far to disk for resume capability."""
    path = Path(md_dir) / "translation_checkpoint.json"
    path.write_text(
        json.dumps({"total_pages": total_pages, "zh_pages": zh_pages}, ensure_ascii=False),
        encoding="utf-8",
    )


def _load_checkpoint(md_dir: str) -> dict | None:
    """Return checkpoint data if it exists, else None."""
    path = Path(md_dir) / "translation_checkpoint.json"
    if not path.exists():
        return None
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except Exception:
        return None


def _restore_completed_jobs(work_dir: str) -> None:
    """On startup, reload any completed jobs saved to disk."""
    import datetime
    for result_file in Path(work_dir).rglob("result.json"):
        try:
            data = json.loads(result_file.read_text(encoding="utf-8"))
            task_id = data["task_id"]
            if not job_store.get(task_id):
                job = job_store.create(data["filename"], task_id=task_id)
                # Use file mtime as created_at if no meta.json exists yet
                meta_path = Path(work_dir) / task_id / "meta.json"
                if meta_path.exists():
                    meta = json.loads(meta_path.read_text(encoding="utf-8"))
                    job._created_at = meta.get("created_at",
                                               datetime.datetime.now().isoformat(timespec="seconds"))
                else:
                    mtime = result_file.stat().st_mtime
                    job._created_at = datetime.datetime.fromtimestamp(mtime).isoformat(timespec="seconds")
                job_store.update(
                    task_id,
                    status=JobStatus.DONE,
                    progress=100,
                    message="完成！（已恢复）",
                    output_dir=data["output_dir"],
                    en_markdown=data["en_markdown"],
                    zh_markdown=data["zh_markdown"],
                )
                _write_meta(work_dir, job_store.get(task_id))
                logger.info(f"Restored completed job {task_id} ({data['filename']})")
        except Exception as e:
            logger.warning(f"Failed to restore job from {result_file}: {e}")


def create_app(work_dir: str = "/tmp/magazine_reader") -> FastAPI:
    from magazine_reader.translate_providers import build_provider_chain, GoogleProvider, BaiduProvider, BailianProvider
    from magazine_reader.usage_tracker import UsageTracker
    from magazine_reader.config_store import ConfigStore

    config_store = ConfigStore(str(Path(work_dir) / "provider_config.json"))
    usage_tracker = UsageTracker(str(Path(work_dir) / "usage.json"))

    # Mutable holder so endpoints can hot-rebuild the chain after key changes
    _chain: list = [build_provider_chain(config_store)]
    logger.info(f"Translation provider chain: {_chain[0].name}")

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
            _run_parse_and_translate, job.task_id, file.filename, file_bytes,
            work_dir, _chain[0], usage_tracker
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

    @app.get("/api/usage")
    async def get_usage():
        return usage_tracker.get_stats()

    @app.get("/api/config/keys")
    async def get_keys():
        cfg = config_store.all()
        return {
            "baidu_api_key": cfg.get("baidu_api_key", ""),
            "baidu_secret_set": bool(cfg.get("baidu_secret")),
            "bailian_api_key_set": bool(cfg.get("bailian_api_key")),
            "bailian_model": cfg.get("bailian_model", "qwen-turbo"),
            "chain": _chain[0].name,
        }

    @app.post("/api/config/keys")
    async def save_keys(body: dict):
        update: dict = {}
        for key in ("baidu_api_key", "baidu_secret", "bailian_api_key", "bailian_model"):
            if key in body and body[key] not in ("", None):
                update[key] = body[key]
        if update:
            config_store.update(**update)
            _chain[0] = build_provider_chain(config_store)
            logger.info(f"Provider chain rebuilt: {_chain[0].name}")
        return {"status": "ok", "chain": _chain[0].name}

    @app.post("/api/config/test")
    async def test_provider(body: dict):
        provider_name = body.get("provider", "")
        test_text = "Hello, world."
        loop = asyncio.get_event_loop()
        try:
            if provider_name == "google":
                p = GoogleProvider()
            elif provider_name == "baidu":
                api_key = config_store.get("baidu_api_key")
                secret = config_store.get("baidu_secret")
                p = BaiduProvider(api_key=api_key, secret_key=secret)
            elif provider_name == "bailian":
                api_key = config_store.get("bailian_api_key")
                model = config_store.get("bailian_model", "qwen-turbo")
                p = BailianProvider(api_key=api_key, model=model)
            else:
                raise HTTPException(400, f"Unknown provider: {provider_name}")
            result_text = await loop.run_in_executor(
                None, lambda: p.translate(test_text)
            )
            return {"status": "ok", "result": result_text}
        except HTTPException:
            raise
        except Exception as e:
            return {"status": "error", "error": str(e)}

    @app.post("/api/magazine/resume/{task_id}")
    async def resume(task_id: str, background_tasks: BackgroundTasks):
        import datetime
        meta_path = Path(work_dir) / task_id / "meta.json"
        if not meta_path.exists():
            raise HTTPException(404, "Task not found")
        meta = json.loads(meta_path.read_text())
        filename = meta["filename"]
        file_stem = Path(filename).stem
        md_files = list((Path(work_dir) / task_id).rglob(f"{file_stem}.md"))
        if not md_files:
            raise HTTPException(400, "Original markdown not found; re-upload the file")
        existing = job_store.get(task_id)
        if not existing:
            job = job_store.create(filename, task_id=task_id)
            job._created_at = meta.get("created_at", datetime.datetime.now().isoformat())
        job_store.update(task_id, status=JobStatus.TRANSLATING, progress=55,
                         output_dir=str(md_files[0].parent),
                         message="正在恢复翻译...")
        _write_meta(work_dir, job_store.get(task_id))
        en_markdown = md_files[0].read_text(encoding="utf-8")
        background_tasks.add_task(
            _resume_translation, task_id, filename, en_markdown,
            str(md_files[0].parent), work_dir, _chain[0], usage_tracker
        )
        return {"task_id": task_id, "status": "resuming"}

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
    task_id: str, filename: str, file_bytes: bytes, work_dir: str, provider=None, usage_tracker=None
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

        # Resume from checkpoint if available
        checkpoint = _load_checkpoint(md_dir)
        zh_pages: list[str] = []
        start_page = 0
        if checkpoint and len(checkpoint["zh_pages"]) < checkpoint["total_pages"]:
            zh_pages = checkpoint["zh_pages"]
            start_page = len(zh_pages)
            logger.info(f"Resuming translation from page {start_page}/{total_pages}")

        for page_num, page_text in enumerate(pages[start_page:], start_page + 1):
            zh_page = await loop.run_in_executor(
                None, lambda pt=page_text: translate_markdown(pt, provider=provider)
            )
            zh_pages.append(zh_page)
            _save_checkpoint(md_dir, total_pages, zh_pages)
            if usage_tracker:
                provider_key = (provider.providers[0].name.split()[0].lower()
                                if hasattr(provider, "providers") else "google")
                usage_tracker.record(provider_key, chars=len(page_text))
            pct = 55 + int(len(zh_pages) / total_pages * 44)   # 55 → 99 %
            job_store.update(
                task_id, progress=pct,
                message=f"Google Translate 翻译中：第 {len(zh_pages)}/{total_pages} 页",
                checkpoint_pages=len(zh_pages),
            )
            _write_meta(work_dir, job_store.get(task_id))

        _PAGE_SEP = '\n\n%%PAGE_BREAK%%\n\n'
        en_paged = _PAGE_SEP.join(pages)
        zh_paged = _PAGE_SEP.join(zh_pages)

        en_fixed = _rewrite_image_paths(en_paged, task_id)
        zh_fixed = _rewrite_image_paths(zh_paged, task_id)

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


async def _resume_translation(
    task_id: str, filename: str, en_markdown: str, md_dir: str, work_dir: str, provider=None, usage_tracker=None
) -> None:
    """Resume translation from checkpoint, then finalize."""
    from magazine_reader.translate import translate_markdown
    loop = asyncio.get_event_loop()
    try:
        pages = _split_markdown_pages(en_markdown)
        total_pages = len(pages)
        checkpoint = _load_checkpoint(md_dir)
        zh_pages: list[str] = checkpoint["zh_pages"] if checkpoint else []
        start_page = len(zh_pages)

        for page_num, page_text in enumerate(pages[start_page:], start_page + 1):
            zh_page = await loop.run_in_executor(
                None, lambda pt=page_text: translate_markdown(pt, provider=provider)
            )
            zh_pages.append(zh_page)
            _save_checkpoint(md_dir, total_pages, zh_pages)
            if usage_tracker:
                provider_key = (provider.providers[0].name.split()[0].lower()
                                if hasattr(provider, "providers") else "google")
                usage_tracker.record(provider_key, chars=len(page_text))
            pct = 55 + int(len(zh_pages) / total_pages * 44)
            job_store.update(task_id, progress=pct, checkpoint_pages=len(zh_pages),
                             message=f"Google Translate 翻译中：第 {len(zh_pages)}/{total_pages} 页")
            _write_meta(work_dir, job_store.get(task_id))

        _PAGE_SEP = '\n\n%%PAGE_BREAK%%\n\n'
        en_paged = _PAGE_SEP.join(pages)
        zh_paged = _PAGE_SEP.join(zh_pages)
        en_fixed = _rewrite_image_paths(en_paged, task_id)
        zh_fixed = _rewrite_image_paths(zh_paged, task_id)
        result_path = Path(md_dir) / "result.json"
        result_path.write_text(
            json.dumps({"task_id": task_id, "filename": filename, "output_dir": md_dir,
                        "en_markdown": en_fixed, "zh_markdown": zh_fixed}, ensure_ascii=False),
            encoding="utf-8",
        )
        job_store.update(task_id, status=JobStatus.DONE, progress=100, message="完成！",
                         en_markdown=en_fixed, zh_markdown=zh_fixed)
        _write_meta(work_dir, job_store.get(task_id))
    except Exception as exc:
        logger.exception(f"Resume job {task_id} failed: {exc}")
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
