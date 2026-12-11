from typing import Any, Dict, List, Optional
from pydantic import BaseModel, Field


class WatchlistItemCreate(BaseModel):
    bond_id: str = Field(..., min_length=5, max_length=12)
    bond_nm: str = Field(..., min_length=1, max_length=40)
    price_op: str = Field(default="", description="'<=' | '<' | ''")
    price_target: Optional[float] = None
    premium_op: str = Field(default="", description="'<' | '<=' | ''")
    premium_target: Optional[float] = None
    change_op: str = Field(default="", description="'<' | '<=' | '>' | ''")
    change_target: Optional[float] = None
    watch_type: str = Field(default="price")
    tags: str = Field(default="")
    notes: str = Field(default="")
    enabled: bool = Field(default=True)


class WatchlistItemUpdate(BaseModel):
    bond_nm: Optional[str] = None
    price_op: Optional[str] = None
    price_target: Optional[float] = None
    premium_op: Optional[str] = None
    premium_target: Optional[float] = None
    change_op: Optional[str] = None
    change_target: Optional[float] = None
    watch_type: Optional[str] = None
    tags: Optional[str] = None
    notes: Optional[str] = None
    enabled: Optional[bool] = None


class MarkdownImportRequest(BaseModel):
    markdown: str = Field(..., min_length=5)
    overwrite_existing: bool = Field(default=True)


class SettingsUpdateRequest(BaseModel):
    settings: Dict[str, Any]


class TestNotifyRequest(BaseModel):
    channel: str = Field(default="all", description="all | feishu | wecom | dingtalk | pushplus | serverchan | smtp | custom")
