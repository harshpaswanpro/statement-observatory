"""Plain names for the long tags companies file under."""

from __future__ import annotations

import re

PLAIN = [
    (r"^EffectOf(ExchangeRate|ChangesInForeignExchangeRate).*(DisposalGroupIncluding|Discontinued(?!Operations$))", "Exchange rate effect on cash, parts being sold"),
    (r"^EffectOf(ExchangeRate|ChangesInForeignExchangeRate)", "Exchange rate effect on cash"),
    (r"^TemporaryEquity", "Shares that holders can hand back"),
    (r"^Redeemable(NoncontrollingInterest|NonControllingInterest)", "Outside stake that holders can hand back"),
    (r"^MinorityInterest$", "Outside owners' share of subsidiaries"),
    (r"^AssetsHeldInTrust", "Money held in trust"),
    (r"^MarketableSecurities", "Marketable securities"),
    (r"^CommitmentsAndContingencies$", "Commitments and contingencies"),
    (r"^PreferredStockValue", "Preferred shares"),
    (r"^(CashProvidedByUsedInOperating|NetCashProvidedByUsedInOperating).*Discontinued", "Operating cash of businesses being sold"),
    (r"^(CashProvidedByUsedInInvesting|NetCashProvidedByUsedInInvesting).*Discontinued", "Investing cash of businesses being sold"),
    (r"^(CashProvidedByUsedInFinancing|NetCashProvidedByUsedInFinancing).*Discontinued", "Financing cash of businesses being sold"),
    (r"^NetCashProvidedByUsedInDiscontinued", "Cash from businesses being sold"),
    (r"^CashCashEquivalents.*DisposalGroup", "Cash held in businesses being sold"),
    (r"^OtherComprehensiveIncome.*ForeignCurrency", "Currency gains outside profit"),
    (r"^OtherComprehensiveIncome", "Gains and losses outside profit"),
    (r"^AccumulatedOtherComprehensiveIncome", "Built-up gains and losses outside profit"),
    (r"^AdditionalPaidInCapital", "Capital paid in above face value"),
    (r"^RetainedEarnings", "Retained earnings"),
    (r"^AssetsCurrent$", "Current assets"),
    (r"^LiabilitiesCurrent$", "Current liabilities"),
    (r"^NetIncomeLoss$|^ProfitLoss$", "Net income"),
    (r"^DepreciationDepletionAndAmortization$|^DepreciationAndAmortization$", "Depreciation"),
    (r"^ShareBasedCompensation$", "Staff paid in shares"),
    (r"^PaymentsToAcquirePropertyPlantAndEquipment$", "Spending on plant and equipment"),
    (r"^AccountsPayableCurrent$", "Owed to suppliers"),
    (r"^AccountsReceivableNetCurrent$", "Owed by customers"),
    (r"^InventoryNet$", "Inventory"),
    (r"^Goodwill$", "Goodwill"),
    (r"^PropertyPlantAndEquipmentNet$", "Plant and equipment"),
    (r"^InterestPaidNet$", "Interest paid"),
    (r"^IncomeTaxesPaidNet$|^IncomeTaxesPaid$", "Tax paid"),
    (r"^IncomeTaxExpenseBenefit$", "Tax charge"),
    (r"^LongTermDebtNoncurrent$", "Long-term debt"),
    (r"^OperatingIncomeLoss$", "Operating profit"),
]


def plain(tag: str) -> str:
    """ "OtherLiabilitiesNoncurrent" becomes "Other liabilities noncurrent" when there is no better name above."""
    for pattern, words in PLAIN:
        if re.search(pattern, tag):
            return words
    text = re.sub(r"(?<=[a-z0-9])(?=[A-Z])|(?<=[A-Z])(?=[A-Z][a-z])", " ", tag).lower()
    return text[:1].upper() + text[1:]


def known(tag: str) -> bool:
    return any(re.search(p, tag) for p, _ in PLAIN)
