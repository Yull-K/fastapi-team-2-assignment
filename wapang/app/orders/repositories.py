from typing import Annotated

from fastapi import Depends
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from wapang.app.items.models import Item
from wapang.app.orders.models import Order, OrderItem, OrderStatus
from wapang.database.connection import get_db_session


class OrderRepository:
    def __init__(self, session: Annotated[AsyncSession, Depends(get_db_session)]) -> None:
        self.session = session

    async def get_items_by_ids(self, item_ids: list[str]) -> list[Item]:
        # 재고 차감 전에 상품 행을 잠그고, 배달비 계산용 상점도 함께 불러옵니다.
        statement = (
            select(Item)
            .where(Item.id.in_(item_ids))
            .options(selectinload(Item.store))
            .with_for_update()
        )
        result = await self.session.scalars(statement)
        return list(result.all())

    async def create_order(
        self,
        user_id: str,
        total_price: int,
        items_with_quantity: list[tuple[Item, int]],
    ) -> Order:
        order = Order(user_id=user_id, total_price=total_price)

        for item, quantity in items_with_quantity:
            order.order_items.append(
                OrderItem(
                    item_id=item.id,
                    item_name=item.name,
                    price=item.price,
                    store_id=item.store_id,
                    quantity=quantity,
                )
            )
            item.stock -= quantity

        self.session.add(order)
        await self.session.flush()
        return order

    async def get_order_by_id(self, order_id: str) -> Order | None:
        # 응답에 필요한 주문상품과 상점을 한 번에 불러옵니다.
        statement = (
            select(Order)
            .where(Order.id == order_id)
            .options(selectinload(Order.order_items).selectinload(OrderItem.store))
            .execution_options(populate_existing=True)
        )
        return await self.session.scalar(statement)

    async def update_order_status(self, order: Order, status: OrderStatus) -> Order:
        order.status = status
        await self.session.flush()
        return order

    async def get_orders_by_user_id(self, user_id: str) -> list[Order]:
        result = await self.session.scalars(
            select(Order).where(Order.user_id == user_id).order_by(Order.id)
        )
        return list(result.all())
