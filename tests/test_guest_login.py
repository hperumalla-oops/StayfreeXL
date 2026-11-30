"""Guest-doctor sessions are accepted by Supabase auth when GUEST_LOGIN is on."""
import pytest

from app.providers.auth import DemoAuth, SupabaseAuth, DEMO_DOCTOR_ID
from app.providers.base import AuthError


@pytest.mark.asyncio
async def test_supabase_accepts_guest_token():
    guest = DemoAuth("s3cret")
    auth = SupabaseAuth("https://example.supabase.co", guest=guest)
    user = await auth.verify(guest.issue())
    assert user.id == DEMO_DOCTOR_ID


@pytest.mark.asyncio
async def test_guest_token_with_wrong_secret_rejected():
    auth = SupabaseAuth("https://example.supabase.co", guest=DemoAuth("s3cret"))
    with pytest.raises(AuthError):
        await auth.verify(DemoAuth("other").issue())
