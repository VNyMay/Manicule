import re
from datetime import date, timedelta
from decimal import Decimal

from ..util import suggest
from .planning_base import (
    guard,
    MONEY_KEYS,
    TABLE_PART,
    canon,
    cells,
    esc,
    group_row,
    head_row,
    money_of,
    number_in,
    read_block,
    row,
    section_of,
    skip,
    table,
)
from .planning_calc import (
    CalcError,
    amount,
    due_date,
    format_date,
    loan_schedule,
    parse_date,
    parse_month,
    percent,
)

BUDGET_KEYS = TABLE_PART | MONEY_KEYS | {"columns"}
INCOME = {
    "income": [
        "revenue",
        "receipts",
        "sales",
        "funding",
        "grants",
        "money in",
        "takings",
        "earnings",
        "donations",
        "fundraising",
    ]
}
SALE_KEYS = MONEY_KEYS | {
    "title",
    "number",
    "date",
    "due",
    "valid",
    "method",
    "seller",
    "seller-address",
    "seller-details",
    "buyer",
    "buyer-address",
    "tax",
    "tax-name",
    "paid",
    "payment",
    "notes",
}
SALES = {
    "invoice": {
        "title": "Invoice",
        "number": "Invoice no.",
        "buyer": "Bill to",
        "total": "Total",
    },
    "quotation": {
        "title": "Quotation",
        "number": "Quote no.",
        "buyer": "Prepared for",
        "total": "Total",
    },
    "receipt": {
        "title": "Receipt",
        "number": "Receipt no.",
        "buyer": "Received from",
        "total": "Total paid",
    },
}
PRICE_KEYS = MONEY_KEYS | {"columns", "title"}
EXPENSE_KEYS = MONEY_KEYS | {"name", "period", "mileage", "unit", "advance", "title"}
MILEAGE = {"mileage", "miles", "mile", "km", "kilometres", "kilometers", "distance"}
STATEMENT_KEYS = TABLE_PART | MONEY_KEYS | {"years", "columns"}
PNL = {
    "revenue": ["sales", "turnover", "income", "sales revenue", "revenues"],
    "cos": [
        "cost of sales",
        "cost of goods sold",
        "cogs",
        "direct costs",
        "cost of revenue",
    ],
    "other": ["other income", "other operating income"],
    "expenses": [
        "operating expenses",
        "overheads",
        "administrative expenses",
        "distribution costs",
        "indirect costs",
        "costs",
        "expense",
    ],
    "finance": ["finance costs", "interest", "finance cost", "interest paid"],
    "tax": ["taxation", "income tax", "corporation tax", "tax expense"],
}
PNL_NAMES = {
    "revenue": "Revenue",
    "cos": "Cost of sales",
    "other": "Other income",
    "expenses": "Expenses",
    "finance": "Finance costs",
    "tax": "Tax",
}
BALANCE = {
    "nca": [
        "non current assets",
        "fixed assets",
        "long term assets",
        "noncurrent assets",
    ],
    "ca": ["current assets"],
    "cl": [
        "current liabilities",
        "liabilities due within one year",
        "creditors due within one year",
    ],
    "ncl": [
        "non current liabilities",
        "long term liabilities",
        "creditors due after one year",
        "noncurrent liabilities",
    ],
    "equity": [
        "capital and reserves",
        "shareholders' equity",
        "shareholders equity",
        "owner's equity",
        "owners equity",
        "capital",
    ],
}
BALANCE_NAMES = {
    "nca": "Non-current assets",
    "ca": "Current assets",
    "cl": "Current liabilities",
    "ncl": "Non-current liabilities",
    "equity": "Equity",
}
LOAN_KEYS = (
    TABLE_PART | MONEY_KEYS | {"amount", "rate", "term", "frequency", "start", "show"}
)
FREQUENCY = {
    "monthly": (12, "month"),
    "weekly": (52, "week"),
    "fortnightly": (26, "fortnight"),
    "quarterly": (4, "quarter"),
    "yearly": (1, "year"),
    "annually": (1, "year"),
}


def add_months(day, count):
    month = day.month - 1 + count
    year = day.year + month // 12
    month = month % 12 + 1
    last = [31, 29 if year % 4 == 0 and (year % 100 or year % 400 == 0) else 28]
    last += [31, 30, 31, 30, 31, 31, 30, 31, 30, 31]
    return date(year, month, min(day.day, last[month - 1]))


def figure(value, money):
    places = max(0, -Decimal(value).normalize().as_tuple().exponent)
    return money.plain(value, decimals=places)


def heading_with(label, money):
    return f"{label} ({money.symbol})" if money.symbol else label


def figures(doc, parts, money, where, name):
    values = []
    for text in parts:
        if not text.strip():
            values.append(None)
            continue
        values.append(number_in(doc, text, money, where, f"'{name}'"))
    return values


def statement_lines(doc, rest, money, table_, label, example):
    groups, order, current = {}, [], None
    for ln in rest:
        title = section_of(ln.text) or (
            ln.text.strip()[:-1] if ln.text.strip().endswith(":") else None
        )
        if title is not None:
            current = canon(title, table_)
            if current is None:
                known = [*table_, *[w for words in table_.values() for w in words]]
                doc.report.error(
                    ln.where,
                    f"'{title}' is not a part of {label}{suggest(title.lower(), known)}",
                )
                continue
            if current not in groups:
                groups[current] = []
                order.append(current)
            continue
        if current is None:
            doc.report.error(
                ln.where,
                f"put '{ln.text.strip()[:40]}' under a heading such as "
                f"'# {example}'",
            )
            continue
        parts = cells(ln.text)
        values = figures(doc, parts[1:], money, ln.where, parts[0])
        if not parts[0] or not values:
            doc.report.error(
                ln.where, f"write 'Name | amount' (found '{ln.text.strip()[:40]}')"
            )
            continue
        groups[current].append({"name": parts[0], "values": values, "ln": ln})
    return groups, order


def column_count(groups, years):
    widest = max(
        [len(item["values"]) for items in groups.values() for item in items] or [1]
    )
    return max(widest, len(years))


def sums(items, count):
    out = []
    for k in range(count):
        out.append(
            sum(
                (item["values"][k] or 0 for item in items if k < len(item["values"])),
                Decimal(0),
            )
        )
    return out


@guard
class Kit:
    DIRS = {
        "budget",
        "invoice",
        "quotation",
        "estimate",
        "receipt",
        "pricelist",
        "price-list",
        "expenses",
        "expense-claim",
        "pnl",
        "profit-loss",
        "income-statement",
        "balancesheet",
        "balance-sheet",
        "loan",
        "repayments",
    }

    def plan_money_cell(self, value, money, brackets=True):
        if value is None:
            return ""
        return money.plain(value, brackets=brackets)

    def dir_budget(self, args, body, line):
        opts, rest = read_block(self, body, line, BUDGET_KEYS)
        money = money_of(self, opts)
        names = [n.strip() for n in (opts.get("columns") or "").replace("\u060c", ",").split(",") if n.strip()]
        names = (names + ["Budget", "Actual"])[:2]
        groups, current = [], None
        for ln in rest:
            title = section_of(ln.text)
            if title is not None:
                current = {
                    "name": title,
                    "items": [],
                    "income": canon(title, INCOME) is not None,
                }
                groups.append(current)
                continue
            parts = cells(ln.text)
            if len(parts) < 2 or not parts[0]:
                self.report.error(
                    ln.where,
                    f"write 'Item | budget | actual' (found '{ln.text.strip()[:40]}')",
                )
                continue
            if len(parts) > 3:
                self.report.error(
                    ln.where,
                    f"'{parts[0]}' has {len(parts) - 1} figures; a budget line has a budget and an actual",
                )
                continue
            values = figures(self, parts[1:3], money, ln.where, parts[0])
            if values[0] is None and parts[1].strip():
                continue
            if current is None:
                current = {"name": "", "items": [], "income": False}
                groups.append(current)
            current["items"].append(
                {
                    "name": parts[0],
                    "plan": values[0] or Decimal(0),
                    "actual": values[1] if len(values) > 1 else None,
                }
            )
        groups = [g for g in groups if g["items"] or g["name"]]
        if not any(g["items"] for g in groups):
            opts.finish(BUDGET_KEYS)
            return
        has_actual = any(i["actual"] is not None for g in groups for i in g["items"])
        has_income = any(g["income"] for g in groups)
        width = 4 if has_actual else 2
        head = [esc(heading_with(names[0], money))]
        if has_actual:
            head += [esc(heading_with(names[1], money)), "Variance"]
        head = head_row(["Item", *head], ["", "r", "r", "r"][:width])
        rows = []

        def figures_row(label, plan, actual, income, cls=""):
            values = [label, self.plan_money_cell(plan, money)]
            if has_actual:
                values.append(self.plan_money_cell(actual, money))
                values.append(self.plan_variance(plan, actual, income, money))
            return row(values, ["", "r", "r", "r"][:width], cls)

        totals = {}
        named = [g for g in groups if g["name"]]
        for group in groups:
            if group["name"]:
                rows.append(group_row(self.inline(group["name"], line), width))
            for item in group["items"]:
                rows.append(
                    figures_row(
                        self.inline(item["name"], line),
                        item["plan"],
                        item["actual"],
                        group["income"],
                    )
                )
            plan = sum((i["plan"] for i in group["items"]), Decimal(0))
            known = all(i["actual"] is not None for i in group["items"])
            actual = (
                sum((i["actual"] or 0 for i in group["items"]), Decimal(0))
                if known
                else None
            )
            totals[id(group)] = (plan, actual)
            if group["name"] and len(named) > 1 and len(group["items"]) > 1:
                rows.append(
                    figures_row(
                        f"Total {esc(group['name'].lower())}",
                        plan,
                        actual,
                        group["income"],
                        "pl-sub",
                    )
                )
        if has_income:
            parts = {True: [Decimal(0), Decimal(0)], False: [Decimal(0), Decimal(0)]}
            known = {True: True, False: True}
            for group in groups:
                plan, actual = totals[id(group)]
                parts[group["income"]][0] += plan
                if actual is None:
                    known[group["income"]] = False
                else:
                    parts[group["income"]][1] += actual
            net_plan = parts[True][0] - parts[False][0]
            net_actual = (
                parts[True][1] - parts[False][1]
                if known[True] and known[False]
                else None
            )
            cost_groups = [g for g in groups if not g["income"]]
            if len(cost_groups) > 1 or len([g for g in groups if g["income"]]) > 1:
                rows.append(
                    figures_row(
                        "Total income",
                        parts[True][0],
                        parts[True][1] if known[True] else None,
                        True,
                        "pl-sub",
                    )
                )
                rows.append(
                    figures_row(
                        "Total costs",
                        parts[False][0],
                        parts[False][1] if known[False] else None,
                        False,
                        "pl-sub",
                    )
                )
            shown = net_actual if net_actual is not None else net_plan
            label = "Surplus" if shown >= 0 else "Deficit"
            rows.append(figures_row(label, net_plan, net_actual, True, "total"))
        else:
            plan = sum((totals[id(g)][0] for g in groups), Decimal(0))
            actuals = [totals[id(g)][1] for g in groups]
            actual = (
                sum(actuals, Decimal(0))
                if all(a is not None for a in actuals)
                else None
            )
            rows.append(figures_row("Total", plan, actual, False, "total"))
        foot = ""
        if has_actual:
            foot = '<div class="src">F favourable, A adverse.</div>'
        table(self, opts, line, head, rows, "budget", True, BUDGET_KEYS, foot)

    def plan_variance(self, plan, actual, income, money):
        if actual is None or plan is None:
            return ""
        gap = actual - plan
        if money.round(gap) == 0:
            return "\u2013"
        good = gap > 0 if income else gap < 0
        mark = "F" if good else "A"
        return f'{money.plain(abs(gap))}<span class="pl-fa">{mark}</span>'

    def plan_sale(self, kind, args, body, line):
        opts, rest = read_block(self, body, line, SALE_KEYS)
        money = money_of(self, opts)
        words = SALES[kind]
        place = money.locale
        lines, explicit = [], False
        default_rate = None
        if (opts.get("tax") or "").strip():
            default_rate = self.plan_rate(opts.get("tax"), line.where, money)
        for ln in rest:
            parts = cells(ln.text)
            if not parts[0]:
                self.report.error(ln.where, "each line starts with a description")
                continue
            if len(parts) == 1:
                self.report.error(
                    ln.where,
                    f"'{parts[0][:40]}' needs a price (write 'Description | quantity | price')",
                )
                continue
            if len(parts) > 4:
                self.report.error(
                    ln.where, "a line is 'Description | quantity | price | tax %'"
                )
                continue
            if len(parts) == 2:
                qty, unit, price_text = Decimal(1), "", parts[1]
                short = True
            else:
                found = re.fullmatch(r"\s*([\d.,]+)\s*(.*?)\s*", parts[1])
                if not found:
                    self.report.error(
                        ln.where, f"the quantity '{parts[1]}' is not a number"
                    )
                    continue
                try:
                    qty = amount(found.group(1), place)
                except CalcError as error:
                    self.report.error(ln.where, f"quantity: {error}")
                    continue
                unit, price_text, short = found.group(2), parts[2], False
            price = number_in(self, price_text, money, ln.where, f"'{parts[0]}'")
            if price is None:
                continue
            rate = None
            if len(parts) == 4 and parts[3].strip():
                rate = self.plan_rate(parts[3], ln.where, money)
                explicit = True
            net = money.round(qty * price)
            lines.append(
                {
                    "name": parts[0],
                    "qty": qty,
                    "unit": unit,
                    "price": price,
                    "net": net,
                    "rate": rate,
                    "short": short,
                }
            )
        seller = (opts.get("seller") or "").strip()
        buyer = (opts.get("buyer") or "").strip()
        if not lines and not seller and not buyer:
            opts.finish(SALE_KEYS)
            return
        rates = {}
        subtotal = Decimal(0)
        for item in lines:
            subtotal += item["net"]
            rate = item["rate"] if item["rate"] is not None else default_rate
            item["shown_rate"] = rate
            if rate is not None:
                rates[rate] = rates.get(rate, Decimal(0)) + item["net"]
        tax_name = (opts.get("tax-name") or "Tax").strip()
        taxes = [
            (rate, base, money.round(base * rate / 100))
            for rate, base in sorted(rates.items(), reverse=True)
        ]
        tax_total = sum((t[2] for t in taxes), Decimal(0))
        total = subtotal + tax_total
        when = self.plan_date(opts.get("date"), line, place)
        facts = []
        if (opts.get("number") or "").strip():
            facts.append((words["number"], esc(opts.get("number").strip())))
        if when:
            facts.append(("Date", esc(format_date(when, place, True))))
        due = None
        if kind == "invoice" and (opts.get("due") or "").strip():
            due = due_date(opts.get("due"), when, place)
            if due is None:
                self.report.error(
                    line.where,
                    f"due must be a date or a number of days, like '30 days' (not '{opts.get('due')}')",
                )
            else:
                facts.append(("Due", esc(format_date(due, place, True))))
        if kind == "quotation" and (opts.get("valid") or "").strip():
            valid = due_date(opts.get("valid"), when, place)
            if valid is None:
                self.report.error(
                    line.where,
                    f"valid must be a date or a number of days, like '30 days' (not '{opts.get('valid')}')",
                )
            else:
                facts.append(("Valid until", esc(format_date(valid, place, True))))
        if kind == "receipt" and (opts.get("method") or "").strip():
            facts.append(("Paid by", self.inline(opts.get("method").strip(), line)))
        title = (opts.get("title") or words["title"]).strip()
        party = self.plan_party(
            seller, opts.get("seller-address"), opts.get("seller-details"), line, True
        )
        fact_rows = "".join(
            f'<div class="pl-fact"><span>{k}</span><span>{v}</span></div>'
            for k, v in facts
        )
        top = (
            f'<div class="pl-sale-top"><div class="pl-sale-from">{party}</div>'
            f'<div class="pl-sale-head"><div class="pl-sale-title">{esc(title)}</div>'
            f'<div class="pl-facts">{fact_rows}</div></div></div>'
        )
        to = ""
        if buyer or (opts.get("buyer-address") or "").strip():
            to = (
                f'<div class="pl-sale-to"><div class="pl-label">{words["buyer"]}</div>'
                f'{self.plan_party(buyer, opts.get("buyer-address"), None, line, False)}</div>'
            )
        table_html = ""
        if lines:
            short = all(item["short"] for item in lines)
            show_tax = explicit and len(rates) > 0
            heads = ["Description"] + (
                [] if short else ["Qty", heading_with("Unit price", money)]
            )
            heads += [f"{esc(tax_name)} %"] if show_tax else []
            heads += [heading_with("Amount", money)]
            classes = (
                [""]
                + ([] if short else ["r", "r"])
                + (["r"] if show_tax else [])
                + ["r"]
            )
            body_rows = []
            for item in lines:
                values = [self.inline(item["name"], line)]
                if not short:
                    qty = figure(item["qty"], money)
                    values += [
                        esc(f"{qty} {item['unit']}".strip()),
                        esc(money.plain(item["price"])),
                    ]
                if show_tax:
                    rate = item["shown_rate"]
                    values.append(esc(figure(rate, money)) if rate is not None else "")
                values.append(esc(money.plain(item["net"])))
                body_rows.append(row(values, classes))
            table_html = f'<table class="data pl-t pl-lines">{head_row([esc(h) for h in heads], classes)}<tbody>{"".join(body_rows)}</tbody></table>'
        sums_html = ""
        if lines:
            items = []
            if taxes:
                items.append(("Subtotal", money(subtotal), ""))
                for rate, base, value in taxes:
                    label = f"{esc(tax_name)} at {esc(figure(rate, money))}%"
                    if len(taxes) > 1:
                        label += f' <span class="pl-muted">on {esc(money(base))}</span>'
                    items.append((label, money(value), ""))
            paid = None
            if kind == "invoice" and (opts.get("paid") or "").strip():
                paid = number_in(self, opts.get("paid"), money, line.where, "paid")
            if paid:
                items.append((words["total"], money(total), "pl-sum-total"))
                items.append(("Paid", money(-paid), ""))
                items.append(("Amount due", money(total - paid), "pl-sum-due"))
            else:
                items.append((words["total"], money(total), "pl-sum-due"))
            sums_html = (
                '<div class="pl-sums">'
                + "".join(
                    f'<div class="pl-sum {cls}"><span>{label}</span><span>{esc(value)}</span></div>'
                    for label, value, cls in items
                )
                + "</div>"
            )
        tail = []
        if (opts.get("payment") or "").strip():
            details = "".join(
                f"<div>{self.inline(p, line)}</div>"
                for p in cells(opts.get("payment"))
                if p
            )
            lead = "Payment" if kind != "receipt" else "Payment details"
            if due and kind == "invoice":
                lead = f"Please pay by {esc(format_date(due, place, True))}"
            tail.append(
                f'<div class="pl-pay"><div class="pl-label">{lead}</div>{details}</div>'
            )
        elif due and kind == "invoice" and lines:
            tail.append(
                f'<div class="pl-pay"><div class="pl-label">Please pay by {esc(format_date(due, place, True))}</div></div>'
            )
        if (opts.get("notes") or "").strip():
            tail.append(
                f'<div class="pl-notes">{self.inline(opts.get("notes").strip(), line)}</div>'
            )
        opts.finish(SALE_KEYS)
        skip(
            self,
            f'<div class="pl-sale pl-{kind}">{top}{to}{table_html}{sums_html}{"".join(tail)}</div>',
        )

    def plan_rate(self, text, where, money):
        try:
            value = percent(text, money.locale)
        except CalcError:
            value = None
        if value is None or value < 0 or value > 100:
            self.report.error(
                where,
                f"a tax rate is a percentage like 20% (not '{str(text).strip()}')",
            )
            return None
        return value

    def plan_date(self, text, line, place):
        text = (text or "").strip()
        if not text:
            return None
        found = parse_date(text, place)
        if found is None:
            self.report.error(
                line.where,
                f"cannot read the date '{text}' (write it like 15 March 2027 or 2027-03-15)",
            )
        return found

    def plan_party(self, name, address, details, line, seller):
        out = []
        if name:
            out.append(
                f'<div class="pl-party-name{" pl-seller" if seller else ""}">{self.inline(name, line)}</div>'
            )
        for part in re.split(r"\s*[|,\u060c]\s*", (address or "").strip()):
            if part:
                out.append(f"<div>{self.inline(part, line)}</div>")
        for part in cells(details or ""):
            if part:
                out.append(f'<div class="pl-muted">{self.inline(part, line)}</div>')
        return f'<div class="pl-party">{"".join(out)}</div>'

    def dir_invoice(self, args, body, line):
        self.plan_sale("invoice", args, body, line)

    def dir_quotation(self, args, body, line):
        self.plan_sale("quotation", args, body, line)

    dir_estimate = dir_quotation

    def dir_receipt(self, args, body, line):
        self.plan_sale("receipt", args, body, line)

    def dir_pricelist(self, args, body, line):
        opts, rest = read_block(self, body, line, PRICE_KEYS)
        money = money_of(self, opts)
        given = (opts.get("columns") or "1").strip()
        if given not in {"1", "2"}:
            self.report.error(line.where, "columns must be 1 or 2")
            given = "1"
        entries, raw = [], []
        for ln in rest:
            title = section_of(ln.text)
            if title is not None:
                entries.append({"section": title})
                continue
            parts = cells(ln.text)
            if not parts[0]:
                self.report.error(ln.where, "each line starts with a name")
                continue
            entries.append(
                {
                    "name": parts[0],
                    "price": parts[1] if len(parts) > 1 else "",
                    "note": " | ".join(parts[2:]),
                    "ln": ln,
                }
            )
        prices = []
        for entry in entries:
            if "name" in entry:
                entry["value"] = self.plan_price(
                    entry["price"], money, entry["ln"].where
                )
                prices.extend(entry["value"][1])
        whole = all(p == p.to_integral_value() for p in prices)
        places = 0 if whole else money.decimals
        for entry in entries:
            if "section" in entry:
                raw.append(
                    f'<div class="pl-pl-sec">{self.inline(entry["section"], line)}</div>'
                )
                continue
            shape, numbers = entry["value"]
            if len(numbers) == 2:
                shown = shape.format(money.span(numbers[0], numbers[1], places))
            else:
                shown = (
                    shape.format(*[money(n, decimals=places) for n in numbers])
                    if numbers
                    else shape
                )
            note = (
                f'<div class="pl-pl-note">{self.inline(entry["note"], line)}</div>'
                if entry["note"]
                else ""
            )
            raw.append(
                f'<div class="pl-pl-row"><div class="pl-pl-line"><span class="pl-pl-name">{self.inline(entry["name"], line)}</span>'
                f'<span class="pl-pl-dots"></span><span class="pl-pl-price">{esc(shown)}</span></div>{note}</div>'
            )
        opts.finish(PRICE_KEYS)
        if not raw:
            return
        title = (opts.get("title") or "").strip()
        head = (
            f'<div class="pl-title">{self.inline(title, line)}</div>' if title else ""
        )
        skip(
            self,
            f'<div class="pl-pricelist" style="--cols:{given}">{head}<div class="pl-pl-body">{"".join(raw)}</div></div>',
        )

    def plan_price(self, text, money, where):
        text = text.strip()
        if not text:
            return "", []
        span = re.fullmatch(r"(.+?)\s*(?:\s-\s|\u2013|\bto\b|-(?=\s*\d))\s*(.+)", text)
        for pattern in (span, None):
            try:
                if pattern is None:
                    return "{}", [amount(text, money.locale)]
                return "{}", [
                    amount(pattern.group(1), money.locale),
                    amount(pattern.group(2), money.locale),
                ]
            except (CalcError, AttributeError):
                continue
        wrapped = re.fullmatch(r"(\D*?)\s*(\d[\d.,]*)\s*(\D*)", text)
        if wrapped:
            try:
                value = amount(wrapped.group(2), money.locale)
                before = wrapped.group(1).replace("{", "").replace("}", "")
                after = wrapped.group(3).replace("{", "").replace("}", "")
                return f"{before} {{}} {after}".strip(), [value]
            except CalcError:
                pass
        return text.replace("{", "(").replace("}", ")"), []

    def dir_expenses(self, args, body, line):
        opts, rest = read_block(self, body, line, EXPENSE_KEYS)
        money = money_of(self, opts)
        place = money.locale
        rate = None
        if (opts.get("mileage") or "").strip():
            rate = number_in(self, opts.get("mileage"), money, line.where, "mileage")
        unit = (opts.get("unit") or "miles").strip()
        rows, total, by = [], Decimal(0), {}
        for ln in rest:
            parts = cells(ln.text)
            if len(parts) != 4:
                self.report.error(
                    ln.where, "write 'Date | Description | Category | Amount'"
                )
                continue
            when, what, kind, cost = parts
            day = parse_date(when, place) if when else None
            if when and day is None:
                self.report.error(
                    ln.where,
                    f"cannot read the date '{when}' (write it like 2 March 2027)",
                )
                continue
            value = number_in(self, cost, money, ln.where, f"'{what or kind}'")
            if value is None:
                continue
            note = ""
            if kind.strip().lower() in MILEAGE:
                if rate is None:
                    self.report.error(
                        ln.where,
                        "mileage lines need 'mileage: 0.45' (the rate per mile or km)",
                    )
                    continue
                note = f' <span class="pl-muted">({esc(figure(value, money))} {esc(unit)} at {esc(money(rate, decimals=max(2, -rate.normalize().as_tuple().exponent)))})</span>'
                value = money.round(value * rate)
            value = money.round(value)
            total += value
            label = kind.strip() or "Other"
            by[label] = by.get(label, Decimal(0)) + value
            rows.append(
                row(
                    [
                        esc(format_date(day, place)) if day else "",
                        self.inline(what, line) + note,
                        self.inline(kind, line),
                        esc(money.plain(value)),
                    ],
                    ["pl-nowrap", "", "", "r"],
                )
            )
        name, period = (opts.get("name") or "").strip(), (
            opts.get("period") or ""
        ).strip()
        if not rows and not name:
            opts.finish(EXPENSE_KEYS)
            return
        rows.append(self.plan_sum_row("Total", money.plain(total), "total"))
        advance = None
        if (opts.get("advance") or "").strip():
            advance = number_in(self, opts.get("advance"), money, line.where, "advance")
        if advance:
            rows.append(self.plan_sum_row("Less advance", money.plain(-advance), ""))
            rows.append(
                self.plan_sum_row("To reimburse", money.plain(total - advance), "total")
            )
        facts = "".join(
            f'<div class="pl-fact"><span>{k}</span><span>{self.inline(v, line)}</span></div>'
            for k, v in (("Claimant", name), ("Period", period))
            if v
        )
        summary = ""
        if len(by) > 1:
            summary = (
                '<div class="src">'
                + " \u00b7 ".join(f"{esc(k)} {esc(money(v))}" for k, v in by.items())
                + "</div>"
            )
        title = (opts.get("title") or "Expense claim").strip()
        head = head_row(
            ["Date", "Description", "Category", esc(heading_with("Amount", money))],
            ["", "", "", "r"],
        )
        opts.finish(EXPENSE_KEYS)
        skip(
            self,
            f'<div class="pl-claim"><div class="pl-title">{esc(title)}</div><div class="pl-facts pl-facts-row">{facts}</div>'
            f'<table class="data pl-t">{head}<tbody>{"".join(rows)}</tbody></table>{summary}</div>',
        )

    def plan_sum_row(self, label, value, cls):
        mark = f' class="{cls}"' if cls else ""
        return f'<tr{mark}><td colspan="3">{label}</td><td class="r">{esc(value)}</td></tr>'

    def plan_statement(self, body, line, table_, label):
        opts, rest = read_block(self, body, line, STATEMENT_KEYS)
        money = money_of(self, opts)
        years = [
            y.strip()
            for y in (opts.get("years") or opts.get("columns") or "").replace("\u060c", ",").split(",")
            if y.strip()
        ]
        example = "Revenue" if table_ is PNL else "Current assets"
        groups, order = statement_lines(self, rest, money, table_, label, example)
        if not any(groups.values()):
            opts.finish(STATEMENT_KEYS)
            return None
        count = column_count(groups, years)
        if years and len(years) != count:
            self.report.error(
                line.where,
                f"{len(years)} years are named but the lines have {count} figures",
            )
        years = (years + [""] * count)[:count]
        for items in groups.values():
            for item in items:
                if len(item["values"]) != count:
                    self.report.error(
                        item["ln"].where,
                        f"'{item['name']}' has {len(item['values'])} figures but other lines have {count}",
                    )
                item["values"] = (item["values"] + [None] * count)[:count]
        return opts, money, groups, order, count, years

    def plan_statement_rows(self, money, count):
        classes = [""] + ["r"] * count

        def figures_row(label, values, cls="", negate=False):
            shown = [
                (
                    esc(money.plain(-v if negate else v, brackets=True))
                    if v is not None
                    else ""
                )
                for v in values
            ]
            return row([label, *shown], classes, cls)

        return figures_row

    def dir_pnl(self, args, body, line):
        found = self.plan_statement(body, line, PNL, "a profit and loss account")
        if found is None:
            return
        opts, money, groups, order, count, years = found
        figures_row = self.plan_statement_rows(money, count)
        rows = []
        total = {key: sums(groups.get(key, []), count) for key in PNL}

        def block(key, negate):
            items = groups.get(key, [])
            if not items:
                return
            if len(items) == 1:
                rows.append(
                    figures_row(
                        self.inline(items[0]["name"], line),
                        items[0]["values"],
                        "",
                        negate,
                    )
                )
                return
            rows.append(group_row(PNL_NAMES[key], count + 1))
            for item in items:
                rows.append(
                    figures_row(
                        self.inline(item["name"], line), item["values"], "pl-in", negate
                    )
                )
            rows.append(
                figures_row(
                    f"Total {PNL_NAMES[key].lower()}", total[key], "pl-sub", negate
                )
            )

        def plus(a, b, sign=1):
            return [x + sign * y for x, y in zip(a, b)]

        block("revenue", False)
        profit = total["revenue"]
        later = any(key in groups for key in ("other", "expenses", "finance", "tax"))
        if "cos" in groups:
            block("cos", True)
            profit = plus(profit, total["cos"], -1)
            if later:
                rows.append(figures_row("Gross profit", profit, "pl-sub"))
        block("other", False)
        profit = plus(profit, total["other"])
        block("expenses", True)
        profit = plus(profit, total["expenses"], -1)
        if "finance" in groups or "tax" in groups:
            rows.append(figures_row("Operating profit", profit, "pl-sub"))
            block("finance", True)
            profit = plus(profit, total["finance"], -1)
            if "tax" in groups:
                if "finance" in groups:
                    rows.append(figures_row("Profit before tax", profit, "pl-sub"))
                block("tax", True)
                profit = plus(profit, total["tax"], -1)
        losing = [p < 0 for p in profit]
        name = "Loss" if all(losing) else "Profit (loss)" if any(losing) else "Profit"
        if "tax" in groups:
            final = f"{name} for the year"
        elif "cos" in groups and not later:
            final = f"Gross {name.lower()}"
        else:
            final = f"Net {name.lower()}"
        rows.append(figures_row(final, profit, "total"))
        heads = [""] + [esc(y) for y in years]
        if money.symbol:
            heads[0] = esc(money.symbol)
        table(
            self,
            opts,
            line,
            head_row(heads, [""] + ["r"] * count),
            rows,
            "pnl",
            True,
            STATEMENT_KEYS,
        )

    dir_profit_loss = dir_pnl
    dir_income_statement = dir_pnl

    def dir_balancesheet(self, args, body, line):
        found = self.plan_statement(body, line, BALANCE, "a balance sheet")
        if found is None:
            return
        opts, money, groups, order, count, years = found
        figures_row = self.plan_statement_rows(money, count)
        rows = []
        total = {key: sums(groups.get(key, []), count) for key in BALANCE}

        def block(key, negate, name):
            items = groups.get(key, [])
            if not items:
                return
            rows.append(group_row(BALANCE_NAMES[key], count + 1))
            for item in items:
                rows.append(
                    figures_row(
                        self.inline(item["name"], line), item["values"], "pl-in", negate
                    )
                )
            if len(items) > 1:
                rows.append(figures_row(name, total[key], "pl-sub", negate))

        block("nca", False, "Total non-current assets")
        block("ca", False, "Total current assets")
        block("cl", True, "Total current liabilities")
        net_current = [a - b for a, b in zip(total["ca"], total["cl"])]
        if "ca" in groups or "cl" in groups:
            rows.append(
                figures_row(
                    (
                        "Net current assets"
                        if all(v >= 0 for v in net_current)
                        else "Net current assets (liabilities)"
                    ),
                    net_current,
                    "pl-sub",
                )
            )
        assets = [a + b for a, b in zip(total["nca"], net_current)]
        if "ncl" in groups:
            rows.append(
                figures_row("Total assets less current liabilities", assets, "pl-sub")
            )
            block("ncl", True, "Total non-current liabilities")
        net = [a - b for a, b in zip(assets, total["ncl"])]
        rows.append(figures_row("Net assets", net, "total"))
        if "equity" in groups:
            block("equity", False, "Total equity")
            if len(groups["equity"]) == 1:
                rows.append(figures_row("Total equity", total["equity"], "total"))
            else:
                rows[-1] = rows[-1].replace('class="pl-sub"', 'class="total"')
            for k in range(count):
                if money.round(net[k]) != money.round(total["equity"][k]):
                    when = f" in {years[k]}" if years[k] else ""
                    self.report.warn(
                        line.where,
                        f"the balance sheet does not balance{when}: net assets are {money.plain(net[k])} but equity is {money.plain(total['equity'][k])}",
                    )
        heads = [esc(money.symbol) if money.symbol else ""] + [esc(y) for y in years]
        table(
            self,
            opts,
            line,
            head_row(heads, [""] + ["r"] * count),
            rows,
            "balance",
            True,
            STATEMENT_KEYS,
        )

    dir_balance_sheet = dir_balancesheet

    def dir_loan(self, args, body, line):
        opts, rest = read_block(self, body, line, LOAN_KEYS)
        money = money_of(self, opts)
        for ln in rest:
            self.report.error(
                ln.where, "loan takes only settings such as 'amount: 15000'"
            )
        given = {
            key: (opts.get(key) or "").strip() for key in ("amount", "rate", "term")
        }
        if not any(given.values()):
            opts.finish(LOAN_KEYS)
            return
        missing = [key for key, value in given.items() if not value]
        if missing:
            self.report.error(
                line.where,
                f"loan needs {', '.join(missing)} (for example amount: 15000, rate: 6.5, term: 3 years)",
            )
            opts.finish(LOAN_KEYS)
            return
        principal = number_in(self, given["amount"], money, line.where, "amount")
        rate = None
        try:
            rate = percent(given["rate"], money.locale)
        except CalcError:
            pass
        if rate is None or rate < 0 or rate > 100:
            self.report.error(
                line.where,
                f"rate is the yearly interest in %, like 6.5 (not '{given['rate']}')",
            )
        frequency = (opts.get("frequency") or "monthly").strip().lower()
        if frequency not in FREQUENCY:
            self.report.error(
                line.where,
                f"frequency must be one of: {', '.join(FREQUENCY)}{suggest(frequency, FREQUENCY)}",
            )
            frequency = "monthly"
        per_year, unit = FREQUENCY[frequency]
        term = re.fullmatch(
            r"\s*(\d+(?:\.\d+)?)\s*(years?|yrs?|y|months?|mos?|m)?\s*",
            given["term"],
            re.I,
        )
        if not term:
            self.report.error(
                line.where,
                f"term is a length like '3 years' or '36 months' (not '{given['term']}')",
            )
        if principal is None or rate is None or not term or principal <= 0:
            if principal is not None and principal <= 0:
                self.report.error(line.where, "amount must be more than 0")
            opts.finish(LOAN_KEYS)
            return
        length = Decimal(term.group(1))
        months = (term.group(2) or "y").lower().startswith("m")
        count = int(length * per_year / 12) if months else int(length * per_year)
        if count < 1 or count > 1200:
            self.report.error(
                line.where, "the term gives fewer than 1 or more than 1200 payments"
            )
            opts.finish(LOAN_KEYS)
            return
        payment, schedule = loan_schedule(
            principal, rate, count, per_year, money.quantum()
        )
        start = None
        if (opts.get("start") or "").strip():
            text = opts.get("start").strip()
            start = parse_date(text, money.locale)
            if start is None:
                month = parse_month(text)
                start = date(*month, 1) if month else None
            if start is None:
                self.report.error(
                    line.where,
                    f"cannot read the start date '{text}' (write it like January 2027)",
                )
        show = (opts.get("show") or "auto").strip().lower()
        if show not in {"auto", "all", "yearly"}:
            self.report.error(line.where, "show must be auto, all or yearly")
            show = "auto"
        yearly = show == "yearly" or (
            show == "auto" and len(schedule) > 60 and per_year > 1
        )
        rows = []
        if yearly:
            heads = ["Year", "Paid", "Interest", "Principal", "Balance"]
            for first in range(0, len(schedule), per_year):
                part = schedule[first : first + per_year]
                values = [
                    sum((r[k] for r in part), Decimal(0))
                    for k in ("payment", "interest", "principal")
                ]
                label = str(first // per_year + 1)
                if start:
                    label = str(self.plan_when(start, part[0]["number"], per_year).year)
                    end = str(self.plan_when(start, part[-1]["number"], per_year).year)
                    label = label if label == end else f"{label}\u2013{end[-2:]}"
                rows.append(
                    row(
                        [
                            label,
                            *[esc(money.plain(v)) for v in values],
                            esc(money.plain(part[-1]["balance"])),
                        ],
                        ["", "r", "r", "r", "r"],
                    )
                )
        else:
            heads = ["No.", "Date"] if start else ["No."]
            heads += ["Payment", "Interest", "Principal", "Balance"]
            for item in schedule:
                values = [str(item["number"])]
                if start:
                    values.append(
                        esc(
                            format_date(
                                self.plan_when(start, item["number"], per_year),
                                money.locale,
                            )
                        )
                    )
                values += [
                    esc(money.plain(item[k]))
                    for k in ("payment", "interest", "principal", "balance")
                ]
                rows.append(row(values, [""] * (2 if start else 1) + ["r"] * 4))
        paid = sum((r["payment"] for r in schedule), Decimal(0))
        interest = sum((r["interest"] for r in schedule), Decimal(0))
        cls = [""] * (len(heads) - 4) + ["r"] * 4
        if yearly:
            cls = ["", "r", "r", "r", "r"]
        rows.append(
            row(
                [
                    "Total",
                    *([""] * (len(heads) - 5 if not yearly else 0)),
                    esc(money.plain(paid)),
                    esc(money.plain(interest)),
                    esc(money.plain(principal)),
                    "",
                ],
                cls,
                "total",
            )
        )
        heads = [
            esc(heading_with(h, money)) if h in {"Payment", "Paid"} else esc(h)
            for h in heads
        ]
        last = schedule[-1]["payment"]
        note = f"{len(schedule)} payments of {money(payment)} a {unit}"
        if last != payment:
            note = f"{len(schedule) - 1} payments of {money(payment)} a {unit} and a last payment of {money(last)}"
        note += f", {figure(rate, money)}% a year. Total interest {money(interest)}, total repaid {money(paid)}."
        table(
            self,
            opts,
            line,
            head_row(heads, cls),
            rows,
            "loan",
            True,
            LOAN_KEYS,
            f'<div class="src">{esc(note)}</div>',
        )

    dir_repayments = dir_loan

    def plan_when(self, start, number, per_year):
        if per_year == 12:
            return add_months(start, number - 1)
        if per_year in (4, 1):
            return add_months(start, (number - 1) * 12 // per_year)
        return start + timedelta(days=(number - 1) * (7 if per_year == 52 else 14))
