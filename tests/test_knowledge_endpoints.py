from __future__ import annotations

from collections.abc import AsyncIterator
from types import SimpleNamespace
from typing import Any

import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient

import app.modules.documents.router as documents_router_module
import app.modules.images.router as images_router_module
from app.core.access import AccessScope
from app.core.config import IngestionSettings
from app.core.exception_handlers import register_exception_handlers
from app.infra.database import get_session
from app.modules.auth.dependencies import get_current_user
from app.modules.auth.service import CurrentUser
from app.modules.documents.router import get_vector_store
from app.modules.documents.router import router as documents_router
from app.modules.documents.schemas import (
    IngestResultItem,
    IngestStats,
    TriggerIngestResponse,
    UploadDocumentResponse,
)
from app.modules.images.router import router as images_router
from app.modules.images.schemas import UploadedImageItem, UploadImagesResponse

PRODUCT_MD = b"""---
doc_id: prod-new
title: New Product Doc
edition: cloud
topic: workflow
---

## Config

Body text.
"""


class _FakeStorage:
    """路由测试使用的空存储替身。"""


class _FakeSession:
    """路由测试使用的空会话替身。"""


class _FakeVectorStore:
    """路由测试使用的空向量库替身。"""


class _FakeDocumentService:
    """记录文档管理路由调用并返回预设结果的服务替身。"""

    upload_result: UploadDocumentResponse
    upload_response_status = "indexed"
    trigger_result: TriggerIngestResponse
    delete_calls: list[tuple[str, AccessScope]] = []
    upload_calls: list[dict[str, Any]] = []
    trigger_calls: list[dict[str, Any]] = []

    def __init__(self, *args: Any, **kwargs: Any) -> None:
        self.args = args
        self.kwargs = kwargs

    async def upload_document(
        self,
        scope: AccessScope,
        source_type: str,
        file_name: str | None,
        content: bytes,
        *,
        force: bool = False,
    ) -> UploadDocumentResponse:
        """记录上传参数并返回预设响应。"""
        self.__class__.upload_calls.append(
            {
                "scope": scope,
                "source_type": source_type,
                "file_name": file_name,
                "content": content,
                "force": force,
            }
        )
        result = self.__class__.upload_result.model_copy(
            update={"status": self.__class__.upload_response_status}
        )
        return result

    async def trigger_ingest(
        self,
        scope: AccessScope,
        request: Any,
    ) -> TriggerIngestResponse:
        """记录重新入库参数并返回预设响应。"""
        self.__class__.trigger_calls.append({"scope": scope, "request": request})
        return self.__class__.trigger_result

    async def delete_document(self, doc_id: str, scope: AccessScope) -> None:
        """记录删除参数。"""
        self.__class__.delete_calls.append((doc_id, scope))


class _FakeImageUploadService:
    """记录图片上传路由调用并返回预设结果的替身。"""

    created = True
    result = UploadImagesResponse(
        items=[
            UploadedImageItem(
                image_id="img_demo",
                file_name="demo.png",
                mime_type="image/png",
                file_size=8,
                sha256="a" * 64,
                width=None,
                height=None,
                url="/api/v1/images/img_demo",
                duplicate=False,
            )
        ]
    )
    calls: list[dict[str, Any]] = []

    def __init__(self, session: Any, storage: Any) -> None:
        self.session = session
        self.storage = storage

    async def upload_images(self, scope: AccessScope, files: list[tuple[str | None, bytes]]):
        """记录上传参数并返回预设响应。"""
        self.__class__.calls.append({"scope": scope, "files": files})
        return self.__class__.result, self.__class__.created


def _make_user(role: str = "admin", tenant_id: str = "tenant-a") -> CurrentUser:
    """构造测试认证用户。"""
    return CurrentUser(
        user_id=1,
        username=f"{role}-{tenant_id}",
        email="user@example.com",
        display_name="Test",
        avatar_key=None,
        tenant_id=tenant_id,
        role=role,
        editions=("cloud", "self-host") if role == "platform_admin" else ("cloud",),
    )


def _build_client(
    monkeypatch: pytest.MonkeyPatch,
    *,
    role: str = "admin",
    tenant_id: str = "tenant-a",
) -> TestClient:
    """挂载文档与图片路由并注入替身依赖。"""
    test_app = FastAPI()
    register_exception_handlers(test_app)
    test_app.include_router(documents_router)
    test_app.include_router(images_router)
    test_app.state.storage = _FakeStorage()

    async def fake_user() -> CurrentUser:
        """返回预设当前用户。"""
        return _make_user(role, tenant_id)

    async def fake_session() -> AsyncIterator[Any]:
        """返回空会话替身。"""
        yield _FakeSession()

    async def fake_vector_store() -> Any:
        """返回空向量库替身。"""
        return _FakeVectorStore()

    test_app.dependency_overrides[get_current_user] = fake_user
    test_app.dependency_overrides[get_session] = fake_session
    test_app.dependency_overrides[get_vector_store] = fake_vector_store

    monkeypatch.setattr(
        documents_router_module,
        "DocumentManagementService",
        _FakeDocumentService,
    )
    monkeypatch.setattr(
        documents_router_module,
        "get_settings",
        lambda: SimpleNamespace(ingestion=IngestionSettings()),
    )
    monkeypatch.setattr(
        images_router_module,
        "ImageUploadService",
        _FakeImageUploadService,
    )
    return TestClient(test_app)


@pytest.fixture(autouse=True)
def _reset_fakes() -> None:
    """重置路由测试替身记录和默认状态。"""
    _FakeDocumentService.upload_calls = []
    _FakeDocumentService.trigger_calls = []
    _FakeDocumentService.delete_calls = []
    _FakeDocumentService.upload_response_status = "indexed"
    _FakeImageUploadService.calls = []
    _FakeImageUploadService.created = True


def test_upload_images_endpoint_returns_201_and_200(monkeypatch: pytest.MonkeyPatch) -> None:
    """验证图片上传路由解析 multipart files 并按是否新建返回 201/200。"""
    client = _build_client(monkeypatch)

    response = client.post(
        "/api/v1/uploads/images",
        files=[("files", ("demo.png", b"\x89PNG\r\n\x1a\nbytes", "image/png"))],
    )
    assert response.status_code == 201
    assert response.json()["data"]["items"][0]["image_id"] == "img_demo"
    assert _FakeImageUploadService.calls[0]["files"] == [("demo.png", b"\x89PNG\r\n\x1a\nbytes")]

    _FakeImageUploadService.created = False
    duplicate = client.post(
        "/api/v1/uploads/images",
        files=[("files", ("demo.png", b"\x89PNG\r\n\x1a\nbytes", "image/png"))],
    )
    assert duplicate.status_code == 200


def test_upload_document_endpoint_returns_201_and_200(monkeypatch: pytest.MonkeyPatch) -> None:
    """验证上传文档路由解析表单、source_type 校验及 201/200 切换。"""
    _FakeDocumentService.upload_result = UploadDocumentResponse(
        doc_id="prod-new",
        source_type="product_doc",
        tenant_scope="*",
        status="indexed",
        stats=IngestStats(parent_count=1, child_count=2, image_count=0),
    )
    client = _build_client(
        monkeypatch,
        role="platform_admin",
        tenant_id="platform",
    )

    response = client.post(
        "/api/v1/documents/upload",
        data={"source_type": "product_doc", "force": "false"},
        files={"file": ("new.md", PRODUCT_MD, "text/markdown")},
    )

    assert response.status_code == 201
    assert response.json()["data"]["doc_id"] == "prod-new"
    assert _FakeDocumentService.upload_calls[0]["scope"].role == "platform_admin"
    assert _FakeDocumentService.upload_calls[0]["source_type"] == "product_doc"
    assert _FakeDocumentService.upload_calls[0]["force"] is False
    assert _FakeDocumentService.upload_calls[0]["content"] == PRODUCT_MD

    _FakeDocumentService.upload_response_status = "skipped"
    skipped = client.post(
        "/api/v1/documents/upload",
        data={"source_type": "product_doc"},
        files={"file": ("new.md", PRODUCT_MD, "text/markdown")},
    )
    assert skipped.status_code == 200
    assert skipped.json()["data"]["status"] == "skipped"


def test_upload_document_endpoint_validates_form(monkeypatch: pytest.MonkeyPatch) -> None:
    """验证 source_type 非法或缺少文件返回统一 422。"""
    client = _build_client(monkeypatch)

    bad_source = client.post(
        "/api/v1/documents/upload",
        data={"source_type": "unknown"},
        files={"file": ("new.md", PRODUCT_MD, "text/markdown")},
    )
    assert bad_source.status_code == 422
    assert bad_source.json()["code"] == "VALIDATION_ERROR"

    missing_file = client.post(
        "/api/v1/documents/upload",
        data={"source_type": "product_doc"},
    )
    assert missing_file.status_code == 422
    assert missing_file.json()["code"] == "VALIDATION_ERROR"


def test_delete_and_trigger_ingest_endpoints(monkeypatch: pytest.MonkeyPatch) -> None:
    """验证删除文档与重新入库路由的请求和响应结构。"""
    _FakeDocumentService.trigger_result = TriggerIngestResponse(
        total=1,
        indexed=1,
        skipped=0,
        failed=0,
        results=[
            IngestResultItem(
                doc_id="sop-new",
                status="indexed",
                parent_count=1,
                child_count=2,
                image_count=0,
                error_message=None,
            )
        ],
    )
    client = _build_client(monkeypatch)

    delete_response = client.delete("/api/v1/documents/sop-new")
    assert delete_response.status_code == 200
    assert delete_response.json() == {
        "code": "OK",
        "message": "success",
        "data": None,
    }
    assert _FakeDocumentService.delete_calls[0][0] == "sop-new"

    trigger_response = client.post(
        "/api/v1/ingest",
        json={"doc_ids": ["sop-new"], "force": True},
    )
    assert trigger_response.status_code == 200
    assert trigger_response.json()["data"]["indexed"] == 1
    request = _FakeDocumentService.trigger_calls[0]["request"]
    assert request.doc_ids == ["sop-new"]
    assert request.force is True

    invalid = client.post("/api/v1/ingest", json={"doc_ids": ["sop-new", "sop-new"]})
    assert invalid.status_code == 422
    assert invalid.json()["code"] == "VALIDATION_ERROR"
