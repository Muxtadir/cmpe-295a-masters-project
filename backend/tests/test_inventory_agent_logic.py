"""Unit tests for InventoryAgent policy and replenishment logic."""

from __future__ import annotations

import pytest
from app.agents.inventory_agent import InventoryAgent
from app.models.inventory_record import InventoryRecord
from app.models.user import User
from app.models.enums import UserRole
from app.database import SessionLocal, Base, engine


@pytest.fixture
def db_session():
    Base.metadata.create_all(bind=engine)
    session = SessionLocal()
    try:
        yield session
    finally:
        session.rollback()
        session.close()


def test_reorder_recommended_when_below_reorder_point(db_session):
    record = InventoryRecord(
        sku="TEST-SKU-1",
        quantity_on_hand=10,
        quantity_on_order=0,
        reorder_point=25,
        max_stock_level=100,
        safety_stock=15,
        lead_time_days=7,
        unit_cost=5.0,
    )
    agent = InventoryAgent()
    # No high forecast deficit; base min-max should order max_stock_level - position = 100 - 10 = 90
    decision, exp = agent.recommend(
        db_session,
        record=record,
        forecast_predictions=None,
        disruption_lead_time_days=None,
        user_id=None,
        forecast_result_id=None,
    )
    assert decision.recommended_order_quantity == 90
    assert decision.decision_type == "replenishment"
    assert exp["base_order_qty_min_max"] == 90


def test_no_reorder_when_above_reorder_point_and_no_deficit(db_session):
    record = InventoryRecord(
        sku="TEST-SKU-2",
        quantity_on_hand=60,
        quantity_on_order=10,
        reorder_point=40,
        max_stock_level=100,
        safety_stock=20,
        lead_time_days=7,
        unit_cost=5.0,
    )
    agent = InventoryAgent()
    # Position = 70 > ROP(40). Forecast lead demand = 10. Projected = 60 > safety(20). No deficit.
    forecast_preds = [{"yhat": 1.4} for _ in range(7)]  # ~10 units over 7 days
    decision, exp = agent.recommend(
        db_session,
        record=record,
        forecast_predictions=forecast_preds,
        disruption_lead_time_days=None,
        user_id=None,
        forecast_result_id=None,
    )
    assert decision.recommended_order_quantity == 0
    assert decision.decision_type == "no_action"


def test_no_double_counting_deficit_and_base_qty(db_session):
    record = InventoryRecord(
        sku="TEST-SKU-3",
        quantity_on_hand=15,
        quantity_on_order=0,
        reorder_point=30,
        max_stock_level=80,
        safety_stock=20,
        lead_time_days=7,
        unit_cost=5.0,
    )
    agent = InventoryAgent()
    # Position = 15 <= ROP(30). Base qty = 80 - 15 = 65.
    # Lead demand = 20. Projected position = 15 - 20 = -5.
    # Stockout deficit = 20 - (-5) = 25.
    # Correct policy takes max(65, 25) = 65, NOT 65 + 25 = 90.
    forecast_preds = [{"yhat": 3.0} for _ in range(7)]  # ~21 units
    decision, exp = agent.recommend(
        db_session,
        record=record,
        forecast_predictions=forecast_preds,
        disruption_lead_time_days=None,
        user_id=None,
        forecast_result_id=None,
    )
    assert decision.recommended_order_quantity == 65
    assert exp["base_order_qty_min_max"] == 65


def test_disruption_lead_time_increases_effective_lead_and_order(db_session):
    record = InventoryRecord(
        sku="TEST-SKU-4",
        quantity_on_hand=40,
        quantity_on_order=0,
        reorder_point=50,
        max_stock_level=120,
        safety_stock=25,
        lead_time_days=7,
        unit_cost=5.0,
    )
    agent = InventoryAgent()
    # Nominal 7 days vs Disrupted 21 days
    forecast_preds = [{"yhat": 5.0} for _ in range(30)]
    decision_normal, _ = agent.recommend(
        db_session,
        record=record,
        forecast_predictions=forecast_preds,
        disruption_lead_time_days=None,
        user_id=None,
        forecast_result_id=None,
    )
    decision_disrupted, exp_d = agent.recommend(
        db_session,
        record=record,
        forecast_predictions=forecast_preds,
        disruption_lead_time_days=21,
        user_id=None,
        forecast_result_id=None,
    )
    assert exp_d["lead_time_days_effective"] == 21
    assert exp_d["disruption_applied"] is True
    assert decision_disrupted.recommended_order_quantity >= decision_normal.recommended_order_quantity


def test_max_single_order_cap_respected(db_session):
    record = InventoryRecord(
        sku="TEST-SKU-5",
        quantity_on_hand=0,
        quantity_on_order=0,
        reorder_point=500,
        max_stock_level=50000,
        safety_stock=500,
        lead_time_days=7,
        unit_cost=1.0,
    )
    agent = InventoryAgent()
    agent._settings.max_single_order_units = 5000
    decision, _ = agent.recommend(
        db_session,
        record=record,
        forecast_predictions=None,
        disruption_lead_time_days=None,
        user_id=None,
        forecast_result_id=None,
    )
    assert decision.recommended_order_quantity <= 5000
