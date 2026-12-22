from pydantic import BaseModel, EmailStr, Field
from typing import List, Dict, Any, Optional


class UserRegister(BaseModel):
    email: EmailStr
    password: str = Field(..., min_length=6)
    full_name: Optional[str] = ""
    phone_number: Optional[str] = ""


class RequestOtpSchema(BaseModel):
    email: EmailStr
    password: str = Field(..., min_length=6)
    full_name: str = Field(..., min_length=2)
    phone_number: str = Field(..., min_length=7, max_length=20)


class VerifyOtpSchema(BaseModel):
    email: EmailStr
    otp: str = Field(..., min_length=4, max_length=8)
    otp_token: Optional[str] = None


class UserLogin(BaseModel):
    email: EmailStr
    password: str
    account_sync_token: Optional[str] = None


class UserResponse(BaseModel):
    id: str
    email: EmailStr
    full_name: Optional[str] = ""
    phone_number: Optional[str] = ""
    email_verified: bool = False
    is_admin: bool
    created_at: str


class Token(BaseModel):
    access_token: str
    token_type: str
    user: UserResponse


class SearchResponse(BaseModel):
    id: str
    user_id: Optional[str]
    query_type: str
    query_val: str
    results: List[Dict[str, Any]]
    created_at: str


class WishlistProduct(BaseModel):
    product_id: str
    title: str
    price: float
    original_price: Optional[float] = None
    discount: Optional[float] = None
    rating: Optional[float] = None
    image_url: Optional[str] = None
    url: str
    site_name: str


class WishlistItemResponse(BaseModel):
    id: str
    user_id: str
    product_id: str
    title: str
    price: Optional[float] = None
    original_price: Optional[float] = None
    discount: Optional[float] = None
    rating: Optional[float] = None
    image_url: Optional[str] = None
    url: str
    site_name: str
    created_at: str


class VisitedItemCreate(BaseModel):
    product_id: Optional[str] = ""
    title: str
    site_name: str
    url: str
    price: Optional[float] = None
    category: Optional[str] = ""
    image_url: Optional[str] = None


class OrderCreate(BaseModel):
    product_id: Optional[str] = ""
    title: str
    site_name: str
    price: float
    url: Optional[str] = ""
    image_url: Optional[str] = None
    quantity: int = Field(default=1, ge=1, le=20)
    status: str = "Order Placed"


class OrderStatusUpdate(BaseModel):
    status: str


class NotificationResponse(BaseModel):
    id: str
    user_id: str
    type: str
    message: str
    read: bool
    created_at: str


class PriceHistoryPoint(BaseModel):
    price: float
    created_at: str


class PriceHistoryResponse(BaseModel):
    site_name: str
    product_key: str
    history: List[PriceHistoryPoint]
