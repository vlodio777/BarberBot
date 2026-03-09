from datetime import date, time

from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession

from app.models import Booking
from app.repositories.booking_repo import BookingRepository
from app.repositories.user_repo import UserRepository
from app.utils.datetime_utils import (
    get_available_dates,
    get_available_times,
    get_alternative_slots,
    now_msk,
    today_msk,
)
from app.config import BOOKING_DAYS_AHEAD

from datetime import timedelta


class BookingService:
    def __init__(self, session: AsyncSession):
        self.session = session
        self.user_repo = UserRepository(session)
        self.booking_repo = BookingRepository(session)

    async def get_available_dates(self) -> list[date]:
        """Возвращает даты с доступными слотами из ближайших 7 дней."""
        today = today_msk()
        dates = [today + timedelta(days=i) for i in range(BOOKING_DAYS_AHEAD)]
        booked = await self.booking_repo.get_booked_hours_for_dates(dates)
        return get_available_dates(booked)

    async def get_available_times(self, target_date: date) -> list[time]:
        """Возвращает доступные слоты для указанной даты."""
        booked = await self.booking_repo.get_booked_hours_for_date(target_date)
        return get_available_times(target_date, booked)

    async def try_book(
        self,
        user_id: int,
        service_name: str,
        service_price: int,
        booking_date: date,
        booking_time: time,
    ) -> Booking | None:
        """
        Прикладная проверка + INSERT в одной транзакции.
        При IntegrityError (partial unique index) → rollback → None.
        """
        try:
            if not await self.booking_repo.is_slot_available(booking_date, booking_time):
                return None
            booking = await self.booking_repo.create_booking(
                user_id=user_id,
                service_name=service_name,
                service_price=service_price,
                booking_date=booking_date,
                booking_time=booking_time,
            )
            await self.session.commit()
            return booking
        except IntegrityError:
            await self.session.rollback()
            return None

    async def get_active_future_bookings(self, user_id: int) -> list[Booking]:
        """Активные будущие записи пользователя."""
        return await self.booking_repo.get_active_future_bookings(user_id, now_msk())

    async def cancel_and_rebook(
        self,
        user_id: int,
        booking_ids: list[int],
        service_name: str,
        service_price: int,
        booking_date: date,
        booking_time: time,
    ) -> Booking | None:
        """
        Атомарная отмена + создание через savepoint.
        При IntegrityError → rollback к savepoint, старые записи остаются active.
        """
        try:
            async with self.session.begin_nested():
                await self.booking_repo.cancel_bookings(booking_ids)
                booking = await self.booking_repo.create_booking(
                    user_id=user_id,
                    service_name=service_name,
                    service_price=service_price,
                    booking_date=booking_date,
                    booking_time=booking_time,
                )
            await self.session.commit()
            return booking
        except IntegrityError:
            await self.session.rollback()
            return None

    async def get_alternative_slots(
        self, target_date: date, occupied_hour: int
    ) -> list[time]:
        """Альтернативные слоты по алгоритму Требования 10.2."""
        booked = await self.booking_repo.get_booked_hours_for_date(target_date)
        return get_alternative_slots(target_date, occupied_hour, booked)

    async def get_alternative_dates(self, exclude_date: date) -> list[date]:
        """Ближайшие даты с доступными слотами (кроме exclude_date)."""
        today = today_msk()
        dates = [today + timedelta(days=i) for i in range(BOOKING_DAYS_AHEAD)]
        booked = await self.booking_repo.get_booked_hours_for_dates(dates)
        available = get_available_dates(booked)
        return [d for d in available if d != exclude_date]
