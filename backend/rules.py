from datetime import date
from pydantic import BaseModel


class Eligibility(BaseModel):
    eligible: bool
    kind: str
    code: str
    explanation: str
    days: int | None = None


def check(status: str, delivered: date | None, reason: str, clock: date, existing=False) -> Eligibility:
    if existing:
        return Eligibility(
            eligible=False,
            kind="handoff",
            code="EXISTING_TICKET",
            explanation="Sản phẩm đã có ticket. Vui lòng theo dõi yêu cầu hiện tại.",
        )
    if status != "delivered" or delivered is None:
        return Eligibility(
            eligible=False,
            kind="handoff",
            code="NOT_DELIVERED",
            explanation="Đơn đã hủy hoặc chưa giao; cần nhân viên kiểm tra trước.",
        )
    days = (clock - delivered).days
    kind = "return" if 0 <= days <= (30 if reason == "defect" else 7) else "warranty"
    allowed = 0 <= days <= (365 if reason == "defect" else 7)
    return Eligibility(
        eligible=allowed,
        kind=kind if allowed else "handoff",
        code="ELIGIBLE" if allowed else "OUTSIDE_POLICY",
        explanation=(
            f"Đã giao {days} ngày. "
            + (
                "Có thể tiếp nhận đổi trả."
                if kind == "return"
                else "Có thể tiếp nhận bảo hành; cần nhân viên xác minh lỗi."
            )
        )
        if allowed
        else "Ngoài điều kiện tự động; vui lòng chuyển nhân viên kiểm tra.",
        days=days,
    )
