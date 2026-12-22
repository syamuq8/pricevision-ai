import datetime
import hashlib
import re
import secrets
from fastapi import APIRouter, Depends, HTTPException, status
from fastapi.security import OAuth2PasswordBearer, OAuth2PasswordRequestForm
from jose import jwt, JWTError
from pydantic import BaseModel

from app.config import settings
from app.models.schemas import (
    RequestOtpSchema,
    Token,
    UserLogin,
    UserRegister,
    UserResponse,
    VerifyOtpSchema,
)
from app.services.email_service import send_otp_email
from app.utils.security import verify_password, get_password_hash, create_access_token
from app import database

router = APIRouter(prefix="/auth", tags=["auth"])

oauth2_scheme = OAuth2PasswordBearer(tokenUrl=f"{settings.API_V1_STR}/auth/login-form")


def _hash_otp(email: str, otp_code: str) -> str:
    payload = f"{email.strip().lower()}:{otp_code.strip()}:{settings.SECRET_KEY}"
    return hashlib.sha256(payload.encode("utf-8")).hexdigest()


def _token_claims_for_user(user: dict) -> dict:
    return {
        "email": user.get("email", ""),
        "full_name": user.get("full_name", ""),
        "phone_number": user.get("phone_number", ""),
        "email_verified": bool(user.get("email_verified", False)),
        "is_admin": bool(user.get("is_admin", False)),
    }


async def _restore_user_from_token_payload(payload: dict, user_id: str):
    """Restore verified session user in ephemeral serverless SQLite if container rotated."""
    if not database.use_sqlite or not payload.get("email"):
        return None
    try:
        return await database.create_user({
            "id": user_id,
            "email": payload["email"],
            "full_name": payload.get("full_name", ""),
            "phone_number": payload.get("phone_number", ""),
            "hashed_password": "!jwt_restored_session!",
            "email_verified": bool(payload.get("email_verified", False)),
            "is_admin": bool(payload.get("is_admin", False)),
        })
    except Exception:
        return await database.get_user_by_email(payload["email"])


async def get_current_user(token: str = Depends(oauth2_scheme)):
    credentials_exception = HTTPException(
        status_code=status.HTTP_401_UNAUTHORIZED,
        detail="Could not validate credentials",
        headers={"WWW-Authenticate": "Bearer"},
    )
    try:
        payload = jwt.decode(token, settings.SECRET_KEY, algorithms=[settings.ALGORITHM])
        user_id: str = payload.get("sub")
        if user_id is None:
            raise credentials_exception
    except JWTError:
        raise credentials_exception

    user = await database.get_user_by_id(user_id)
    if user is None:
        user = await _restore_user_from_token_payload(payload, user_id)
    if user is None:
        raise credentials_exception
    return user


oauth2_scheme_optional = OAuth2PasswordBearer(tokenUrl=f"{settings.API_V1_STR}/auth/login-form", auto_error=False)


async def get_current_user_optional(token: str | None = Depends(oauth2_scheme_optional)):
    if not token:
        return None
    try:
        payload = jwt.decode(token, settings.SECRET_KEY, algorithms=[settings.ALGORITHM])
        user_id: str = payload.get("sub")
        if user_id is None:
            return None
        user = await database.get_user_by_id(user_id)
        if user is None:
            user = await _restore_user_from_token_payload(payload, user_id)
        return user
    except Exception:
        return None


async def get_current_admin_user(current_user: dict = Depends(get_current_user)):
    if not current_user.get("is_admin", False):
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="The user does not have enough privileges",
        )
    return current_user


@router.post("/login-form", response_model=Token, include_in_schema=False)
async def login_form(form_data: OAuth2PasswordRequestForm = Depends()):
    user = await database.get_user_by_email(form_data.username.strip().lower())
    if not user or not verify_password(form_data.password, user["hashed_password"]):
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Incorrect email or password",
        )
    access_token = create_access_token(user["id"], extra_claims=_token_claims_for_user(user))
    return {
        "access_token": access_token,
        "token_type": "bearer",
        "user": UserResponse(**user),
    }


@router.post("/request-otp")
async def request_registration_otp(req: RequestOtpSchema):
    """Validate new user details and send a 6-digit OTP to the email before account creation."""
    email_clean = req.email.strip().lower()
    existing = await database.get_user_by_email(email_clean)
    if existing:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="A user with this email already exists. Please sign in.",
        )

    phone_digits = re.sub(r"\D", "", req.phone_number or "")
    if len(phone_digits) < 7 or len(phone_digits) > 15:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Please enter a valid phone number (7 to 15 digits).",
        )

    otp_code = f"{secrets.randbelow(900000) + 100000}"
    otp_hash = _hash_otp(email_clean, otp_code)
    hashed_pwd = get_password_hash(req.password)
    expires_dt = datetime.datetime.now(datetime.timezone.utc) + datetime.timedelta(minutes=10)

    await database.save_email_otp(
        email=email_clean,
        full_name=req.full_name.strip(),
        phone_number=req.phone_number.strip(),
        hashed_password=hashed_pwd,
        otp_hash=otp_hash,
        expires_at=expires_dt.isoformat(),
    )

    # Signed stateless challenge fallback so serverless multi-container verification works seamlessly
    otp_token = jwt.encode(
        {
            "purpose": "email_otp",
            "email": email_clean,
            "full_name": req.full_name.strip(),
            "phone_number": req.phone_number.strip(),
            "hashed_password": hashed_pwd,
            "otp_hash": otp_hash,
            "exp": expires_dt,
        },
        settings.SECRET_KEY,
        algorithm=settings.ALGORITHM,
    )

    mail_res = send_otp_email(email_clean, otp_code, req.full_name.strip())
    if not mail_res.get("sent"):
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail=mail_res.get("error") or "Failed to send verification OTP to email.",
        )

    return {
        "message": mail_res["message"],
        "email": email_clean,
        "otp_token": otp_token,
        "expires_in_seconds": 600,
        "delivery_mode": "email",
    }


@router.post("/verify-otp")
async def verify_registration_otp(req: VerifyOtpSchema):
    """Verify the email OTP and create the verified account."""
    email_clean = req.email.strip().lower()
    existing = await database.get_user_by_email(email_clean)
    if existing:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="This email is already verified and registered. Please sign in.",
        )

    pending = await database.get_email_otp(email_clean)
    candidate_data = None

    if pending:
        try:
            exp_dt = datetime.datetime.fromisoformat(pending["expires_at"])
            if exp_dt.tzinfo is None:
                exp_dt = exp_dt.replace(tzinfo=datetime.timezone.utc)
            if datetime.datetime.now(datetime.timezone.utc) <= exp_dt:
                candidate_data = pending
        except Exception:
            pass

    if not candidate_data and req.otp_token:
        try:
            decoded = jwt.decode(req.otp_token, settings.SECRET_KEY, algorithms=[settings.ALGORITHM])
            if decoded.get("purpose") == "email_otp" and decoded.get("email") == email_clean:
                candidate_data = decoded
        except JWTError:
            candidate_data = None

    if not candidate_data:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="OTP expired or not found. Please request a new OTP.",
        )

    expected_hash = candidate_data.get("otp_hash", "")
    actual_hash = _hash_otp(email_clean, req.otp)
    if not secrets.compare_digest(expected_hash, actual_hash):
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Invalid OTP code. Please check and try again.",
        )

    new_user = await database.create_user({
        "email": email_clean,
        "full_name": candidate_data.get("full_name", ""),
        "phone_number": candidate_data.get("phone_number", ""),
        "hashed_password": candidate_data["hashed_password"],
        "email_verified": True,
        "is_admin": False,
    })
    await database.delete_email_otp(email_clean)

    await database.add_notification(
        user_id=new_user["id"],
        n_type="account_verified",
        message=f"Welcome {new_user['full_name'] or email_clean}! Your email is verified.",
    )

    account_sync_token = jwt.encode(
        {
            "purpose": "verified_account_sync",
            "id": new_user["id"],
            "email": email_clean,
            "full_name": new_user.get("full_name", ""),
            "phone_number": new_user.get("phone_number", ""),
            "hashed_password": candidate_data["hashed_password"],
            "exp": datetime.datetime.now(datetime.timezone.utc) + datetime.timedelta(minutes=20),
        },
        settings.SECRET_KEY,
        algorithm=settings.ALGORITHM,
    )

    return {
        "message": "Email verified and account created! Please sign in using your Email ID and Password.",
        "user": UserResponse(**new_user),
        "account_sync_token": account_sync_token,
    }


@router.post("/register", response_model=UserResponse)
async def register(user_in: UserRegister):
    email_clean = user_in.email.strip().lower()
    user = await database.get_user_by_email(email_clean)
    if user:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="A user with this email already exists",
        )

    hashed_pwd = get_password_hash(user_in.password)
    user_dict = {
        "email": email_clean,
        "full_name": user_in.full_name,
        "phone_number": user_in.phone_number or "",
        "hashed_password": hashed_pwd,
        "email_verified": True,
        "is_admin": False,
    }

    new_user = await database.create_user(user_dict)
    return UserResponse(**new_user)


@router.post("/login", response_model=Token)
async def login(user_in: UserLogin):
    email_clean = user_in.email.strip().lower()
    user = await database.get_user_by_email(email_clean)

    # Restore verified account on ephemeral serverless /tmp SQLite instances when container rotated between verify & login
    if not user and database.use_sqlite and user_in.account_sync_token:
        try:
            decoded = jwt.decode(
                user_in.account_sync_token,
                settings.SECRET_KEY,
                algorithms=[settings.ALGORITHM],
            )
            if (
                decoded.get("purpose") == "verified_account_sync"
                and decoded.get("email") == email_clean
                and verify_password(user_in.password, decoded.get("hashed_password", ""))
            ):
                user = await database.create_user({
                    "id": decoded.get("id"),
                    "email": email_clean,
                    "full_name": decoded.get("full_name", ""),
                    "phone_number": decoded.get("phone_number", ""),
                    "hashed_password": decoded["hashed_password"],
                    "email_verified": True,
                    "is_admin": False,
                })
        except JWTError:
            user = None

    if not user or not verify_password(user_in.password, user["hashed_password"]):
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Incorrect email or password",
        )
    access_token = create_access_token(user["id"], extra_claims=_token_claims_for_user(user))
    return {
        "access_token": access_token,
        "token_type": "bearer",
        "user": UserResponse(**user),
    }


@router.get("/me", response_model=UserResponse)
async def read_users_me(current_user: dict = Depends(get_current_user)):
    return UserResponse(**current_user)


class GoogleAuthRequest(BaseModel):
    token: str
    email: str
    name: str


@router.post("/google-login", response_model=Token)
async def google_login(auth_req: GoogleAuthRequest):
    email_clean = auth_req.email.strip().lower()
    user = await database.get_user_by_email(email_clean)
    if not user:
        hashed_pwd = get_password_hash("google_authenticated_user_123!")
        user_dict = {
            "email": email_clean,
            "full_name": auth_req.name,
            "phone_number": "",
            "hashed_password": hashed_pwd,
            "email_verified": True,
            "is_admin": False,
        }
        user = await database.create_user(user_dict)

    access_token = create_access_token(user["id"], extra_claims=_token_claims_for_user(user))
    return {
        "access_token": access_token,
        "token_type": "bearer",
        "user": UserResponse(**user),
    }
