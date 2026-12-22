from typing import Literal
from pydantic import BaseModel, Field




# Small in-memory order database (Zero DB overengineering for PoC)
MOCK_ORDERS = {
    "ORD-101": {
        "item": "Boat Airdopes 141",
        "status": "Delayed at Ghaziabad Hub",
        "amount_inr": 1299,
        "refund_eligible": True,
    },
    "ORD-102": {
        "item": "Mechanical Keyboard",
        "status": "Delivered yesterday",
        "amount_inr": 3499,
        "refund_eligible": False,
    },
}


class SupportReply(BaseModel):
    """Strict output schema jisme agent ko jawab dena hoga."""
    order_id: str
    status_summary: str
    refund_eligible: bool
    next_step: Literal["offer_refund", "track_only", "ask_order_id"] = Field(
        description="Customer ke liye agla action"
    )


def check_order_status(order_id: str) -> str:
    """
    Order ID ke basis par current delivery status aur refund eligibility check karta hai.
    Example order_id: 'ORD-101'
    """
    order = MOCK_ORDERS.get(order_id.strip().upper())
    if not order:
        return f"Order {order_id} system mein nahi mila."
    return (
        f"Item: {order['item']}, Status: {order['status']}, "
        f"Amount: ₹{order['amount_inr']}, Refund Eligible: {order['refund_eligible']}"
    )


 
