"""
API: /api/upload — 上传教材接口。

请求: multipart/form-data {file?, text?, course_type}
返回: {material_id, title, knowledge_points[], total_kps}
"""

from __future__ import annotations

import logging
import os
from typing import Optional

from fastapi import APIRouter, Depends, File, Form, HTTPException, UploadFile

from backend.api.auth import verify_token
from backend.db.connection import get_connection
from backend.db.materials import insert_material
from backend.engine.knowledge import parse_knowledge
from backend.llm.client import create_llm

logger = logging.getLogger(__name__)
router = APIRouter()


@router.post("/api/upload", dependencies=[Depends(verify_token)])
async def upload_material(
    file: Optional[UploadFile] = File(None),
    text: Optional[str] = Form(None),
    course_type: str = Form(...),
):
    """上传教材 — 支持 PDF 文件或粘贴文本，自动解析知识点。"""
    if not file and not (text and text.strip()):
        raise HTTPException(400, "请上传文件或粘贴文本")
    if not course_type:
        raise HTTPException(400, "course_type 为必填字段")

    # 提取文本
    content = ""
    source = "text"
    title = ""

    if file:
        # PDF 文件
        if not file.filename.lower().endswith(".pdf"):
            raise HTTPException(400, "仅支持 PDF 文件")
        source = "pdf"
        title = file.filename.rsplit(".", 1)[0] if file.filename else "未命名教材"
        try:
            from PyPDF2 import PdfReader
            from io import BytesIO
            bytes_data = await file.read()
            max_size = int(os.getenv("MAX_UPLOAD_SIZE", str(10 * 1024 * 1024)))
            if len(bytes_data) > max_size:
                max_mb = max_size // (1024 * 1024)
                raise HTTPException(
                    413, f"文件大小超过限制，最大允许 {max_mb}MB"
                )
            reader = PdfReader(BytesIO(bytes_data))
            pages = []
            for page in reader.pages:
                t = page.extract_text()
                if t:
                    pages.append(t.strip())
            content = "\n\n".join(pages)
            if not content:
                raise HTTPException(400, "无法从 PDF 中提取文本，PDF 可能为扫描件")
        except ImportError:
            raise HTTPException(500, "PDF 解析需要 PyPDF2 库")
    elif text:
        content = text.strip()
        title = content[:50] + "…" if len(content) > 50 else content

    if not content:
        raise HTTPException(400, "未能提取到有效内容")

    # 初始化数据库
    db = await get_connection()
    try:
        # 创建材料记录
        material = await insert_material(
            db,
            title=title,
            content=content,
            course_type=course_type,
            source=source,
        )
        material_id = material["material_id"]

        # 创建 LLM 并解析知识点
        llm = create_llm(temperature=0.3, max_tokens=8192)
        kps = await parse_knowledge(db, llm, content, course_type, material_id)

        # 向量化并写入 FAISS 索引
        from backend.rag.splitter import split_text
        from backend.rag.indexer import build_index, load_index
        texts = []; metadatas = []
        for kp in kps:
            chunks = split_text(kp.content, chunk_size=300, overlap=30)
            for c in chunks:
                texts.append(c["content"])
                metadatas.append({"source_type": "kp", "source_id": kp.kp_id, "title": kp.title})
        if texts:
            from pathlib import Path
            index_dir = "faiss-index"; idx_name = "default"
            vs = load_index(index_dir, idx_name)
            if vs:
                logger.info(f"Adding {len(texts)} chunks to existing FAISS index")
                vs.add_texts(texts=texts, metadatas=metadatas)
                from backend.rag.indexer import save_index
                save_index(vs, index_dir, idx_name)
            else:
                logger.info(f"Building new FAISS index with {len(texts)} chunks")
                build_index(texts, metadatas, index_dir, idx_name)
            logger.info(f"FAISS index updated: {len(texts)} chunks, {len(kps)} KPs")

        # 构建返回
        kp_list = [
            {
                "id": kp.kp_id,
                "title": kp.title,
                "difficulty": kp.difficulty,
                "summary": kp.summary,
            }
            for kp in kps
        ]

        return {
            "material_id": material_id,
            "title": title,
            "knowledge_points": kp_list,
            "total_kps": len(kps),
        }
    except Exception as exc:
        logger.exception("Upload failed")
        raise HTTPException(500, f"解析失败: {exc}")
    finally:
        await db.close()
