from datetime import timedelta
from sqlalchemy import select
from backend.db import Session, User, Product, Order, Item, Ticket, today
from backend.security import password_hash


def seed(db, clock=None):
    clock = clock or today()
    if db.get(User, "c1"):
        return
    for i, name in enumerate(["Minh Anh", "Hoàng Nam", "Thu Hà", "Support Team"], 1):
        staff = i == 4
        db.add(
            User(
                id=f"c{i}",
                name=name,
                email="staff@demo.local" if staff else f"customer{i}@demo.local",
                role="staff" if staff else "customer",
                password_hash=password_hash("Demo123!"),
            )
        )
    names = [
        ("Aurora Pro", "Tai nghe", 2490000),
        ("Studio One", "Tai nghe", 1890000),
        ("Pocket DAC", "DAC", 1290000),
        ("Air Lite", "Tai nghe", 990000),
        ("Balanced Cable", "Phụ kiện", 390000),
        ("Desktop DAC", "DAC", 3490000),
        ("Foam Tips", "Phụ kiện", 190000),
        ("Travel Case", "Phụ kiện", 290000),
    ]
    for i, (name, category, price) in enumerate(names, 1):
        db.add(Product(id=f"p{i}", name=name, category=category, price=price))
    db.flush()
    ages = [5, 45, None, None, 8, 3, 2, 366, 30, 7, 365, 31]
    for i, age in enumerate(ages, 1):
        db.add(
            Order(
                id=f"SF-{i:04}",
                user_id="c2" if i == 5 else "c3" if i == 12 else "c1",
                status="shipped" if i == 3 else "cancelled" if i == 4 else "delivered",
                delivered=clock - timedelta(days=age) if age is not None else None,
                tracking=f"DEMO-{i:06}",
            )
        )
    db.flush()
    for i in range(1, 13):
        db.add(Item(id=f"I{i:02}", order_id=f"SF-{i:04}", product_id=f"p{(i - 1) % 8 + 1}"))
    db.add(Item(id="I60", order_id="SF-0006", product_id="p5"))
    db.flush()
    db.add(
        Ticket(
            id="T-DEMO-01",
            user_id="c1",
            order_id="SF-0007",
            item_id="I07",
            action_id="seed-1",
            kind="return",
            issue="Tai nghe mất tiếng",
            status="reviewing",
            sources=[],
        )
    )
    db.commit()


if __name__ == "__main__":
    with Session() as db:
        seed(db)
        print(f"Seed ready: {len(db.scalars(select(Order)).all())} orders")
