from __future__ import annotations

import uuid
from dataclasses import dataclass

from sqlalchemy.ext.asyncio import AsyncSession

from app.config import Settings
from app.db.models import Doctor
from app.providers import Providers


@dataclass
class Ctx:
    settings: Settings
    providers: Providers
    session: AsyncSession
    doctor: Doctor
    base_url: str = ""

    @property
    def doctor_id(self) -> uuid.UUID:
        return self.doctor.id
