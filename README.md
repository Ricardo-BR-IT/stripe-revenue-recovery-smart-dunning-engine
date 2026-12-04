# Stripe Revenue Recovery & Smart Dunning Engine (STRIPE)

Automates intelligent retry windows based on real-time decline codes (e.g., do_not_honor vs insufficient_funds) and dynamically schedules localized fallback payment methods to minimize involuntary churn.

- **Live Cloud Console & OAuth Install:** https://www.cronorio.com.br/platform-hub/apps/stripe/stripe-revenue-recovery-smart-dunning-engine
- **REST Execution Endpoint:** `https://www.cronorio.com.br/platform-hub/api/stripe/stripe-revenue-recovery-smart-dunning-engine/execute`
- **Webhook Receiver:** `https://www.cronorio.com.br/platform-hub/webhooks/stripe/stripe-revenue-recovery-smart-dunning-engine`
- **Commercial License (Stripe / PIX):** https://www.cronorio.com.br/venture-studio/apps/stripe-revenue-recovery-smart-dunning-engine/checkout.php?plan=Pro&amount=79

## Run Tests Locally
```bash
pytest test_handler.py -v
```
