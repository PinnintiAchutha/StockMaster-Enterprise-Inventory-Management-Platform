"""Local multi-currency conversion service for multi-branch enterprise operations.

Uses configurable local exchange rates with zero external API dependencies.
"""

from __future__ import annotations

from decimal import Decimal

from stockmaster.core.exceptions import ValidationError

DEFAULT_EXCHANGE_RATES_TO_USD: dict[str, Decimal] = {
    "USD": Decimal("1.0000"),
    "EUR": Decimal("1.0850"),
    "GBP": Decimal("1.2700"),
    "CAD": Decimal("0.7350"),
    "AUD": Decimal("0.6550"),
    "INR": Decimal("0.0120"),
    "JPY": Decimal("0.0067"),
    "SGD": Decimal("0.7450"),
}


class CurrencyConverter:
    """Deterministic local currency converter supporting custom rate overrides."""

    def __init__(self, custom_rates_to_usd: dict[str, Decimal] | None = None) -> None:
        self.rates = dict(DEFAULT_EXCHANGE_RATES_TO_USD)
        if custom_rates_to_usd:
            for code, rate in custom_rates_to_usd.items():
                if rate <= Decimal("0"):
                    raise ValidationError(f"Exchange rate for '{code}' must be positive.")
                self.rates[code.strip().upper()] = rate

    def supported_currencies(self) -> list[str]:
        """Return sorted list of supported ISO currency codes."""
        return sorted(self.rates.keys())

    def convert(
        self,
        amount: Decimal | float | int,
        from_currency: str,
        to_currency: str,
    ) -> Decimal:
        """Convert a monetary amount between two supported currencies."""
        src = from_currency.strip().upper()
        dst = to_currency.strip().upper()
        if src not in self.rates:
            raise ValidationError(f"Unsupported source currency '{src}'.")
        if dst not in self.rates:
            raise ValidationError(f"Unsupported target currency '{dst}'.")

        dec_amount = Decimal(str(amount))
        if src == dst:
            return round(dec_amount, 2)

        usd_amount = dec_amount * self.rates[src]
        converted = usd_amount / self.rates[dst]
        return round(converted, 2)
