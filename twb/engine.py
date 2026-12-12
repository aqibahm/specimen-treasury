"""Workbench: orchestrates the end-to-end flow (statements -> cash -> payments -> bank -> reconciliation)."""
from __future__ import annotations

import copy
from dataclasses import dataclass, field
from datetime import date, datetime, timedelta

from . import accounting, banksim, camt053, cashpos, controls, mt101, mt940, pain001, recon, statement_checks
from .bizcal import add_business_days
from .models import Statement
from .refdata import ACCOUNTS, BANKS, GROUP_NAME, USERS
from .synth import AS_OF, PRIOR, SUBMITTED_AT, scenario


@dataclass
class AuditEvent:
    ts: datetime
    user: str
    action: str
    obj: str
    detail: str


@dataclass
class Workbench:
    as_of: date = AS_OF
    sc: object = None
    raw_files: dict = field(default_factory=dict)        # filename -> (format, bytes/str)
    statements: list = field(default_factory=list)       # imported (accepted) statements
    import_log: list = field(default_factory=list)       # (file, account, status, findings)
    rejected_accounts: set = field(default_factory=set)
    recon_stats: dict = field(default_factory=dict)
    audit: list = field(default_factory=list)
    outbound: dict = field(default_factory=dict)         # filename -> bytes/str
    pain002: dict = field(default_factory=dict)
    bank_results: list = field(default_factory=list)
    sent_msg_ids: set = field(default_factory=set)
    next_day_loaded: bool = False
    intraday: dict = field(default_factory=dict)          # acct -> funding moved in today (book transfers)
    clock: datetime = SUBMITTED_AT

    # ------------------------------------------------------------------ setup
    @classmethod
    def create(cls, seed: int = 7) -> "Workbench":
        wb = cls(sc=scenario(seed))
        wb._render_bank_files()
        wb.import_all()
        wb.validate_payments()
        return wb

    def log(self, user: str, action: str, obj: str, detail: str = ""):
        self.clock += timedelta(seconds=37)
        self.audit.append(AuditEvent(self.clock, user, action, obj, detail))

    def _render_bank_files(self):
        """Banks 'send' yesterday's statements in their own formats."""
        by_bank = {}
        for s in self.sc.statements:
            by_bank.setdefault(ACCOUNTS[s.acct_id].bic, []).append(s)
        for bic, stmts in by_bank.items():
            bank = BANKS[bic]
            if bank.statement_format == "MT940":
                txt = "\n".join(mt940.write(s, ACCOUNTS[s.acct_id].iban, bank.carries_e2e) for s in stmts)
                self.raw_files[f"{bic}_{PRIOR:%Y%m%d}_MT940.txt"] = ("MT940", txt)
            else:
                xml = camt053.write(stmts, {a: x.iban for a, x in ACCOUNTS.items()},
                                    {a: x.bic for a, x in ACCOUNTS.items()}, f"{bic}-STMT-{PRIOR:%Y%m%d}",
                                    datetime(2026, 12, 10, 2, 15), include_e2e=bank.carries_e2e)
                self.raw_files[f"{bic}_{PRIOR:%Y%m%d}_camt053.xml"] = ("camt.053", xml)

    # ------------------------------------------------------------------ statements
    def parse_file(self, name: str, fmt: str, content) -> list[Statement]:
        lookup = {x.iban: a for a, x in ACCOUNTS.items()}
        if fmt == "MT940":
            text = content if isinstance(content, str) else content.decode()
            return mt940.parse(text, lookup)
        return camt053.parse(content if isinstance(content, bytes) else content.encode(), lookup)

    def import_all(self, files: dict | None = None):
        """Import the banks' files (default) or user-uploaded files {name: (format, content)}."""
        uploaded = files is not None
        files = files if uploaded else self.raw_files
        for name, (fmt, content) in files.items():
            for s in self.parse_file(name, fmt, content):
                findings = statement_checks.validate(s, self.sc.last_seq, None if uploaded else PRIOR)
                status = "REJECTED" if any(f[0] == "ERROR" for f in findings) else \
                    ("ACCEPTED WITH WARNINGS" if findings else "ACCEPTED")
                self.import_log.append({"file": name, "format": fmt, "account": s.acct_id, "stmt_id": s.stmt_id,
                                        "seq": s.seq_no, "date": s.stmt_date, "entries": len(s.entries),
                                        "opening": s.opening, "closing": s.closing, "status": status,
                                        "findings": findings})
                if status == "REJECTED":
                    if not any(st.acct_id == s.acct_id for st in self.statements):
                        self.rejected_accounts.add(s.acct_id)
                    self.log("system", "STATEMENT_REJECTED", s.acct_id, "; ".join(m for _, m in findings))
                    continue
                self.sc.last_seq[s.acct_id] = s.seq_no
                for e in s.entries:
                    recon.categorise(e)
                self.statements.append(s)
                self.log("system", "STATEMENT_IMPORTED", s.acct_id, f"{fmt} seq {s.seq_no}, {len(s.entries)} entries")
        self.run_recon()

    def all_entries(self):
        return [e for s in self.statements for e in s.entries]

    def run_recon(self):
        self.recon_stats = recon.reconcile(self.all_entries(), self.sc.expected)
        self.log("system", "AUTO_RECONCILIATION", "all accounts",
                 f"{self.recon_stats['auto']}/{self.recon_stats['total']} auto ({self.recon_stats['rate']:.0%})")

    def manual_match(self, entry_id: str, item_id: str, user: str):
        e = next(x for x in self.all_entries() if x.entry_id == entry_id)
        x = next(i for i in self.sc.expected if i.item_id == item_id)
        e.recon_status, e.recon_rule, e.matched_to = "MATCHED", f"Manual by {USERS[user][0]}", x.item_id
        e.flow_code = x.flow_code or e.flow_code
        x.status = "MATCHED"
        self.log(user, "MANUAL_MATCH", entry_id, f"→ {item_id}")

    # ------------------------------------------------------------------ cash
    def balances(self) -> dict[str, float]:
        """Prior-day closing booked balances (the opening position for today)."""
        return {s.acct_id: s.closing for s in self.statements if s.stmt_date < self.as_of}

    def available(self) -> dict[str, float]:
        b = self.balances()
        return {a: v + self.intraday.get(a, 0.0) for a, v in b.items()}

    def cash_position(self):
        prior = [s for s in self.statements if s.stmt_date < self.as_of]
        rows = cashpos.position(prior, self.sc.payments, self.sc.expected, self.as_of, self.rejected_accounts)
        for r in rows:
            adj = self.intraday.get(r["account"], 0.0)
            if adj and r["projected"] is not None:
                r["inflows"] += max(adj, 0)
                r["released_out"] += max(-adj, 0)
                for k in ("projected", "projected_after_pending", "headroom"):
                    r[k] += adj
                r["projected_sar"] = cashpos.to_sar(r["projected_after_pending"], r["ccy"])
        return rows

    def proposals(self):
        return cashpos.proposals(self.cash_position())

    def execute_funding(self, user: str = "lina") -> list[dict]:
        """Execute FUND proposals as same-day book transfers between own accounts."""
        done = []
        for pr in self.proposals():
            if pr["type"].startswith("FUND") and pr["from"] and pr["amount"] > 0:
                self.intraday[pr["from"]] = self.intraday.get(pr["from"], 0.0) - pr["amount"]
                self.intraday[pr["to"]] = self.intraday.get(pr["to"], 0.0) + pr["amount"]
                self.log(user, "BOOK_TRANSFER", f"{pr['from']} → {pr['to']}", f"{pr['ccy']} {pr['amount']:,.0f} ({pr['type']})")
                done.append(pr)
        return done

    # ------------------------------------------------------------------ payments
    def validate_payments(self):
        controls.validate_run(self.sc.payments, self.sc.beneficiaries, self.as_of, SUBMITTED_AT, self.balances())
        self.log("ravi", "ERP_PAYMENT_RUN_IMPORTED", "AP run F110",
                 f"{len(self.sc.payments)} payments via SFTP from SAP S/4HANA")
        summary = {}
        for p in self.sc.payments:
            summary[p.status] = summary.get(p.status, 0) + 1
        self.log("system", "PAYMENT_VALIDATION", "AP run F110", ", ".join(f"{k}: {v}" for k, v in summary.items()))

    def approve(self, pay_id: str, user: str):
        p = next(x for x in self.sc.payments if x.pay_id == pay_id)
        ok, msg = controls.approve(p, user, self.sc.beneficiaries, self.clock)
        self.log(user, "APPROVE" if ok else "APPROVE_DENIED", pay_id, msg)
        return ok, msg

    def reject(self, pay_id: str, user: str, reason: str):
        p = next(x for x in self.sc.payments if x.pay_id == pay_id)
        ok, msg = controls.reject(p, user, reason)
        self.log(user, "REJECT", pay_id, reason)
        return ok, msg

    def auto_approve_demo(self):
        """Walk eligible payments through realistic approvals (used by the 'run end to end' button)."""
        chain = ["omar", "lina", "faisal", "hana"]
        for p in self.sc.payments:
            for u in chain:
                if p.status != "PENDING APPROVAL":
                    break
                self.approve(p.pay_id, u)

    def generate_files(self):
        approved = [p for p in self.sc.payments if p.status == "APPROVED"]
        by_bank = {}
        for p in approved:
            by_bank.setdefault(ACCOUNTS[p.debit_acct].bic, []).append(p)
        self.outbound = {}
        for bic, ps in by_bank.items():
            bank = BANKS[bic]
            msg_id = f"SPC-{bic[:4]}-{self.as_of:%Y%m%d}-{len(self.sent_msg_ids) + 1:03d}"
            xml = pain001.build(ps, self.sc.beneficiaries, bank.pain001_version, msg_id, self.clock, GROUP_NAME)
            self.outbound[f"{msg_id}_{bank.pain001_version}.xml"] = xml
            for p in ps:
                p.msg_id = msg_id
            if bank.statement_format == "MT940":     # legacy bank also offered MT101 (for comparison)
                self.outbound[f"{msg_id}_MT101.txt"] = mt101.write(ps, self.sc.beneficiaries, msg_id)
        self.log("system", "PAYMENT_FILES_GENERATED", f"{len(by_bank)} banks",
                 f"{len(approved)} payments, " + ", ".join(self.outbound))
        return self.outbound

    def send_to_banks(self):
        avail = {ACCOUNTS[a].iban: v for a, v in self.available().items()}
        by_iban = {b.account: b for b in self.sc.beneficiaries.values()}
        self.bank_results = []
        for name, xml in self.outbound.items():
            if not name.endswith(".xml"):
                continue
            sts, results = banksim.process(xml, by_iban, avail, self.sent_msg_ids, self.clock, self.as_of)
            self.sent_msg_ids.add(results[0]["msg_id"])
            self.pain002[name.replace(".xml", "_pain002.xml")] = sts
            self.bank_results.extend(results)
            statuses = banksim.parse_pain002(sts)
            for p in self.sc.payments:
                if p.e2e_id in statuses:
                    p.bank_status, p.bank_reason = statuses[p.e2e_id]
                    p.status = "REJECTED BY BANK" if p.bank_status == "RJCT" else "SENT"
            self.log("system", "PAIN002_RECEIVED", name, ", ".join(f"{k}:{v[0]}" for k, v in list(statuses.items())[:6]))
        return self.bank_results

    def load_next_day(self):
        """Tomorrow morning: today's end-of-day statements arrive with the executed payments and today's book
        transfers; they are reconciled against what was sent."""
        if self.next_day_loaded or not self.bank_results:
            return
        from .models import Entry, ExpectedItem
        iban_to_acct = {x.iban: a for a, x in ACCOUNTS.items()}
        carries = {a: BANKS[x.bic].carries_e2e for a, x in ACCOUNTS.items()}
        for p in self.sc.payments:
            if p.status == "SENT" and p.execution_date == self.as_of:
                self.sc.expected.append(ExpectedItem(p.pay_id, p.debit_acct, p.execution_date, -p.amount, p.ccy,
                                                     self.sc.beneficiaries[p.ben_id].name, p.invoice_ref, p.e2e_id,
                                                     "PAYMENT", p.flow_code))
        executed = banksim.book_executed(self.bank_results, iban_to_acct, self.as_of, carries)
        for acct, delta in self.intraday.items():
            executed.append(Entry(acct, self.as_of, self.as_of, abs(delta), "CRDT" if delta > 0 else "DBIT",
                                  f"BT{self.as_of:%y%m%d}{abs(hash(acct)) % 1000:03d}", "PMNT",
                                  "RCDT" if delta > 0 else "ICDT", "BOOK", "NTRF", "", ACCOUNTS[acct].entity,
                                  "", "BOOK TRANSFER OWN ACCOUNTS FUNDING"))
        by_acct = {}
        for e in executed:
            by_acct.setdefault(e.acct_id, []).append(e)
        for acct_id, es in by_acct.items():
            prev = next((s for s in reversed(self.statements) if s.acct_id == acct_id), None)
            opening = prev.closing if prev else 0.0
            for k, e in enumerate(es, 1):
                e.entry_id = f"{acct_id}-{self.as_of:%m%d}-{k:03d}"
                recon.categorise(e)
                if e.btc_subfamily == "BOOK":
                    e.flow_code, e.category_rule = "IC-SWEEP", "BTC PMNT/*/BOOK (own-account transfer)"
            s = Statement(acct_id, f"{acct_id[:8]}{self.as_of:%y%m%d}", self.sc.last_seq.get(acct_id, 0) + 1,
                          self.as_of, ACCOUNTS[acct_id].ccy, opening, round(opening + sum(e.signed for e in es), 2),
                          es, BANKS[ACCOUNTS[acct_id].bic].statement_format)
            self.statements.append(s)
            self.sc.last_seq[acct_id] = s.seq_no
        booked = {e.e2e_id for e in executed if e.e2e_id} | {r["e2e"] for r in self.bank_results
                                                             if r["status"] == "ACSP"}
        for p in self.sc.payments:
            if p.status == "SENT" and p.e2e_id in booked:
                p.status = "EXECUTED"
                p.bank_status = "ACSC"
        self.next_day_loaded = True
        self.log("system", "EOD_STATEMENTS_RECEIVED", f"{len(by_acct)} accounts",
                 f"{len(executed)} entries for {self.as_of:%d %b} booked")
        self.run_recon()

    def run_end_to_end(self):
        self.auto_approve_demo()
        self.execute_funding()
        self.generate_files()
        self.send_to_banks()
        self.load_next_day()

    def journals(self):
        return accounting.journals(self.all_entries())

    def kpis(self) -> dict:
        ps = self.sc.payments
        n = len(ps)
        sent = [p for p in ps if p.status in ("SENT", "EXECUTED", "REJECTED BY BANK")]
        touched = [p for p in ps if p.issues and any(s in ("ERROR", "HOLD", "RISK", "WARN") for s, *_ in p.issues)]
        reported = len({s.acct_id for s in self.statements})
        return {
            "statement_receipt": reported / len(ACCOUNTS),
            "auto_recon": self.recon_stats.get("rate", 0.0),
            "stp": 1 - len(touched) / n if n else 0,
            "bank_rejections": sum(p.status == "REJECTED BY BANK" for p in ps) / len(sent) if sent else 0.0,
            "blocked": sum(p.status == "BLOCKED" for p in ps),
            "held": sum(p.status == "COMPLIANCE HOLD" for p in ps),
        }
