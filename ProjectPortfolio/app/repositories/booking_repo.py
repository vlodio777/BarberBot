from datetime import date, time, datetime

from sqlalchemy import select, and_, or_, update
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from app.models import Booking


class BookingRepository:
    def __init__(self, session: AsyncSession):
        self._session = session

    async def get_booked_hours_for_date(self, target_date: date) -> set[int]:
        """Возвращает множество занятых часов (active) на указанную дату."""
        result = await self._session.execute(
            select(Booking.booking_time).where(
                and_(
                    Booking.booking_date == target_date,
                    Booking.status == "active",
                )
            )
        )
        return {row[0].hour for row in result.all()}

    async def get_booked_hours_for_dates(self, dates: list[date]) -> dict[date, set[int]]:
        """Возвращает словарь {date: set(hour)} для списка дат (active записи)."""
        if not dates:
            return {}
        result = await self._session.execute(
            select(Booking.booking_date, Booking.booking_time).where(
                and_(
                    Booking.booking_date.in_(dates),
                    Booking.status == "active",
                )
            )
        )
        booked: dict[date, set[int]] = {d: set() for d in dates}
        for row in result.all():
            booked[row[0]].add(row[1].hour)
        return booked

    async def is_slot_available(self, target_date: date, target_time: time) -> bool:
        """Проверяет, свободен ли слот (нет active записи на date+time)."""
        result = await self._session.execute(
            select(Booking.id).where(
                and_(
                    Booking.booking_date == target_date,
                    Booking.booking_time == target_time,
                    Booking.status == "active",
                )
            ).limit(1)
        )
        return result.scalar_one_or_none() is None

    async def create_booking(
        self,
        user_id: int,
        service_name: str,
        service_price: int,
        booking_date: date,
        booking_time: time,
    ) -> Booking:
        """Создаёт запись со статусом active."""
        booking = Booking(
            user_id=user_id,
            service_name=service_name,
            service_price=service_price,
            booking_date=booking_date,
            booking_time=booking_time,
            status="active",
        )
        self._session.add(booking)
        await self._session.flush()
        return booking

    async def get_active_future_bookings(
        self, user_id: int, now_dt: datetime
    ) -> list[Booking]:
        """
        Возвращает активные будущие записи пользователя,
        отсортированные по дате+времени по возрастанию.
        Будущие: booking_date > today OR (booking_date == today AND booking_time > now_time).
        """
        today = now_dt.date()
        now_time = now_dt.time()
        result = await self._session.execute(
            select(Booking)
            .where(
                and_(
                    Booking.user_id == user_id,
                    Booking.status == "active",
                    or_(
                        Booking.booking_date > today,
                        and_(
                            Booking.booking_date == today,
                            Booking.booking_time > now_time,
                        ),
                    ),
                )
            )
            .order_by(Booking.booking_date, Booking.booking_time)
        )
        return list(result.scalars().all())

    async def cancel_bookings(self, booking_ids: list[int]) -> None:
        """Устанавливает статус cancelled для указанных записей."""
        if not booking_ids:
            return
        await self._session.execute(
            update(Booking)
            .where(Booking.id.in_(booking_ids))
            .values(status="cancelled")
        )
        await self._session.flush()

    async def get_today_bookings(self, today: date) -> list[Booking]:
        """Возвращает все active записи на указанную дату, отсортированные по времени."""
        result = await self._session.execute(
            select(Booking)
            .options(selectinload(Booking.user))
            .where(
                and_(
                    Booking.booking_date == today,
                    Booking.status == "active",
                )
            )
            .order_by(Booking.booking_time)
        )
        return list(result.scalars().all())
