from __future__ import annotations

import pytest
from handler import execute_action, handle_webhook


def test_execute_action_analyze_decline_codes_default_payload():
    """
    Tests execute_action with 'analyze_decline_codes' action using the exact required default payload
    and verifies structural invariants and numeric fields.
    """
    payload = {
        "charge_id": "ch_3Mv1a2LkdJ3W",
        "customer_id": "cus_N7x4K9mPq2",
        "amount": 4900,
        "currency": "usd",
        "decline_code": "insufficient_funds",
        "attempt_count": 2,
        "allow_fallback": True,
    }
    tenant_ctx = {"access_token": "mock_token_123"}

    result = execute_action("analyze_decline_codes", payload, tenant_ctx)

    assert isinstance(result, dict)
    assert result["action"] == "analyze_decline_codes"
    assert result["status"] == "success"
    assert result["charge_id"] == "ch_3Mv1a2LkdJ3W"
    assert result["customer_id"] == "cus_N7x4K9mPq2"
    assert result["decline_code"] == "insufficient_funds"
    assert result["decline_classification"] == "transient"
    assert result["recommended_fallback"] == "pix_or_secondary_card"
    assert isinstance(result["base_recovery_probability"], float)
    assert result["base_recovery_probability"] == 0.78
    assert "stripe_api_sync" in result
    assert "timestamp" in result


def test_execute_action_secondary_actions_and_brazil_pix():
    """
    Tests secondary actions 'schedule_smart_retry' and 'trigger_fallback_collection'
    with B2B edge-case values (e.g., Brazilian currency 'brl' and valid CPF).
    """
    # Test schedule_smart_retry
    retry_payload = {
        "charge_id": "ch_brazil_123",
        "customer_id": "cus_br_789",
        "amount": 15000,
        "currency": "brl",
        "decline_code": "expired_card",
        "attempt_count": 1,
    }
    tenant_ctx = {"tenant_id": "tenant_br_01"}

    retry_result = execute_action("schedule_smart_retry", retry_payload, tenant_ctx)
    assert retry_result["action"] == "schedule_smart_retry"
    assert retry_result["status"] == "success"
    assert retry_result["amount_cents"] == 15000
    assert retry_result["currency"] == "brl"
    assert "retry_schedule_details" in retry_result
    assert retry_result["retry_schedule_details"]["retry_recommended"] is True

    # Test trigger_fallback_collection with a valid CPF (11 digits, valid Mod-11 check digits)
    # 52998224725 is a known valid test CPF
    fallback_payload = {
        "charge_id": "ch_brazil_123",
        "customer_id": "cus_br_789",
        "amount": 15000,
        "currency": "brl",
        "allow_fallback": True,
        "tax_id": "52998224725",
    }

    fallback_result = execute_action("trigger_fallback_collection", fallback_payload, tenant_ctx)
    assert fallback_result["action"] == "trigger_fallback_collection"
    assert fallback_result["status"] == "triggered"
    assert fallback_result["fallback_channel"] == "pix"
    assert fallback_result["brazil_document_validation"]["valid"] is True
    assert fallback_result["brazil_document_validation"]["type"] == "CPF"
    assert "pix_qr_code_url" in fallback_result["fallback_payload_details"]


def test_handle_webhook_stripe_event():
    """
    Tests handle_webhook with a realistic stripe webhook event payload (invoice.payment_failed)
    verifying handled is True and proper workflow orchestration.
    """
    webhook_payload = {
        "id": "evt_1MvWebhookTest",
        "object": "event",
        "data": {
            "object": {
                "id": "ch_webhook_test_999",
                "customer": "cus_webhook_abc",
                "amount_due": 9900,
                "currency": "usd",
                "attempt_count": 1,
                "last_payment_error": {
                    "code": "insufficient_funds"
                }
            }
        }
    }
    tenant_ctx = {"tenant_id": "tenant_webhook_xyz", "access_token": "token_abc"}

    result = handle_webhook("invoice.payment_failed", webhook_payload, tenant_ctx)

    assert isinstance(result, dict)
    assert result["handled"] is True
    assert result["event_type"] == "invoice.payment_failed"
    assert result["tenant_id"] == "tenant_webhook_xyz"
    assert "execution_result" in result
    assert result["execution_result"]["workflow"] == "automated_dunning_cascade"
    assert "analysis" in result["execution_result"]
    assert "schedule" in result["execution_result"]
    assert "fallback_trigger" in result["execution_result"]


def test_boundary_zero_and_invalid_values():
    """
    Tests boundary conditions, max retry limits, invalid documents, and invalid types
    raising appropriate errors or yielding suspended statuses.
    """
    # 1. Test max retry limit exceeded leading to suspended retry status
    payload = {
        "charge_id": "ch_boundary_01",
        "customer_id": "cus_boundary_01",
        "amount": 1000,
        "decline_code": "stolen_card",  # max_retries is 0 for stolen_card
        "attempt_count": 1,
    }
    result = execute_action("schedule_smart_retry", payload, {})
    assert result["status"] == "suspended"
    assert result["retry_schedule_details"]["retry_recommended"] is False
    assert result["retry_schedule_details"]["projected_recovery_probability"] == 0.0

    # 2. Test invalid CPF/CNPJ triggers failed_validation on fallback collection
    fallback_payload = {
        "charge_id": "ch_boundary_02",
        "customer_id": "cus_boundary_02",
        "currency": "brl",
        "allow_fallback": True,
        "tax_id": "11111111111",  # Repeated digits are invalid CPF
    }
    fallback_result = execute_action("trigger_fallback_collection", fallback_payload, {})
    assert fallback_result["status"] == "failed_validation"
    assert fallback_result["brazil_document_validation"]["valid"] is False

    # 3. Test invalid argument types raise ValueError
    with pytest.raises(ValueError):
        execute_action("analyze_decline_codes", "not_a_dict", {})

    with pytest.raises(ValueError):
        execute_action("analyze_decline_codes", {}, "not_a_dict")

    with pytest.raises(ValueError):
        handle_webhook("invoice.payment_failed", "not_a_dict", {})