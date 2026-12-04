"""The gateway, manifests, consent strings, redaction and the grounding check on hand-made cases."""
from datetime import UTC, datetime

import iab_tcf
import pytest

from governor.core import pii
from governor.core.gateway import Call, decide
from governor.core.grounding import check, hallucinated
from governor.core.manifest import Manifest, problems, tier
from governor.core.tcf import TCFError, TCString, decode, encode
from governor.paths import governance

CFG = governance()
T = datetime(2026, 2, 1, tzinfo=UTC)


def tc(purposes, vendors=frozenset()):
    return encode(TCString(T, T, 5, 7, 1, "EN", 120, 4, False, frozenset(purposes), frozenset(), frozenset(), "DE", frozenset(vendors), frozenset()))


def app(**kw):
    base = dict(app="mkt-001", department="Marketing", owner="p001", purposes=("campaign_measurement",),
                tools=("analytics.users", "docs.search"), model="anthropic/claude@eu-central", eval_suite="golden/mkt-001")
    base.update(kw)
    return Manifest(**base)


def test_tier_follows_the_data_and_autonomy():
    assert tier(app(), CFG) == 2  # end-user data
    assert tier(app(autonomy="act"), CFG) == 3
    assert tier(app(purposes=("engineering_help",), tools=("code.search",)), CFG) == 1
    assert tier(app(purposes=("hr_helpdesk",), tools=("hr.absence",)), CFG) == 3  # special category


def test_manifest_problems():
    assert problems(app(), CFG) == []
    assert "tool data 'employee_personal' is outside every declared purpose" in problems(app(tools=("analytics.users", "hr.records")), CFG)
    assert any("must run in the EU" in p for p in problems(app(model="openai/gpt@us-east"), CFG))
    assert "no eval suite" in problems(app(eval_suite=""), CFG)


def test_tcf_round_trip_matches_the_reference_decoder():
    s = tc({1, 7, 9}, {755, 793})
    ours, ref = decode(s), iab_tcf.decode_v2(s)
    assert ours.purpose_consents == {1, 7, 9} == {k for k, v in ref.purposes_consent.items() if v}
    assert ours.vendor_consents == {755, 793} == {k for k, v in ref.consented_vendors.items() if v}
    assert ours.allows(7) and not ours.allows(4) and ours.allows(9, vendor=755) and not ours.allows(9, vendor=1)


def test_malformed_consent_is_not_consent():
    with pytest.raises(TCFError):
        decode("not*base64")
    with pytest.raises(TCFError):
        decode(tc({7})[:10])


def test_gateway_removes_end_users_without_consent_for_the_purpose():
    users = (("u1", tc({7, 9})), ("u2", tc({7})), ("u3", "garbage"), ("u4", tc({1, 7, 9, 10})))
    d = decide(app(), Call("mkt-001", "campaign_measurement", "tool", tool="analytics.users", users=users), CFG)
    assert d.action == "allow" and d.users_kept == ("u1", "u4") and d.users_dropped == 2


def test_gateway_denies_what_the_manifest_does_not_declare():
    d = decide(app(), Call("mkt-001", "campaign_measurement", "tool", tool="hr.records"), CFG)
    assert d.action == "deny" and d.drift == ["undeclared tool hr.records"]
    d = decide(app(), Call("mkt-001", "hr_helpdesk", "tool", tool="docs.search"), CFG)
    assert d.action == "deny" and d.drift == ["undeclared purpose hr_helpdesk"]


def test_writes_need_a_person_in_higher_tiers():
    m = app(purposes=("sales_research",), tools=("crm.accounts", "crm.update"), department="Sales")
    assert decide(m, Call(m.app, "sales_research", "tool", tool="crm.update"), CFG).action == "needs_approval"
    assert decide(m, Call(m.app, "sales_research", "tool", tool="crm.update", approved=True), CFG).action == "allow"


def test_model_calls_are_redacted_and_kept_in_the_eu():
    d = decide(app(), Call("mkt-001", "campaign_measurement", "model", text="Mail mette.12@shop.de about card 4111 1111 1111 1111"), CFG)
    assert d.action == "allow" and d.redacted == 2 and "[EMAIL]" in d.text and "[CARD]" in d.text
    d = decide(app(model="openai/gpt@us-east"), Call("mkt-001", "campaign_measurement", "model", text="hi"), CFG)
    assert d.action == "deny" and d.drift


def test_pii_checks_cut_false_positives():
    kinds = [h.kind for h in pii.find("IBAN DE89 3704 0044 0532 0130 00, bad DE88 3704 0044 0532 0130 00, CPR 150385-1234, not 350385-1234")]
    assert kinds == ["iban", "cpr"]
    assert pii.find("invoice INV-482913 and order 4111111111111112") == []


def test_grounding_catches_changed_numbers_and_missing_clauses():
    src = ["The annual licence fee for Isar Travel is EUR 12,000 payable in March 2026. Either party may terminate with 30 days written notice."]
    assert not hallucinated("Isar Travel pays an annual licence fee of EUR 12,000 in March 2026.", src)
    assert hallucinated("Isar Travel pays an annual licence fee of EUR 13,000 in March 2026.", src)
    v = check("Either party may terminate with 30 days written notice. The customer may cancel any time for a full refund.", src)
    assert [x.supported for x in v] == [True, False]
