import pytest

from app.guardrails.pii import redact


@pytest.mark.parametrize(
    "text, hidden, label",
    [
        # Our sample data uses the reserved .example domain; it must still be caught.
        ("E101's email is priya.sharma@lumora.example", "priya.sharma@lumora.example", "<EMAIL_ADDRESS>"),
        ("Write to a.b-c@mail.co.in for help", "a.b-c@mail.co.in", "<EMAIL_ADDRESS>"),
        ("Call me on +91 98765 43210", "98765 43210", "<PHONE_NUMBER>"),
        ("Call me on (415) 555-0132", "555-0132", "<PHONE_NUMBER>"),
        ("My card is 4111 1111 1111 1111", "4111 1111 1111 1111", "<CREDIT_CARD>"),
        ("Pay to GB82 WEST 1234 5698 7654 32", "GB82 WEST", "<IBAN_CODE>"),
        ("My PAN is ABCPE1234F", "ABCPE1234F", "<IN_PAN>"),
        ("Aadhaar 2345 6789 0124", "2345 6789 0124", "<IN_AADHAAR>"),
    ],
)
def test_personal_details_are_replaced_by_a_label(text, hidden, label):
    redacted = redact(text)

    assert hidden not in redacted
    assert label in redacted


@pytest.mark.parametrize(
    "text",
    [
        "E102 has 15 of 24 days left (9 used). Sick leave: 10 of 12.",
        "Asset LUM-L-0103, a ThinkPad T480, assigned on 2024-03-11.",
        "Claims over 5000 INR need approval within 30 days. (Expense Policy > Limits)",
        "VPN server 10.0.0.12; IT helpdesk extension 4455.",
        "Error code 0x80070005 on build 22631.4317, ticket INC-20261216-0042.",
        # Names stay: they say whose record it is, and finding them needs a large model.
        "Rahul Verma (E102) works in Engineering.",
    ],
)
def test_normal_helpdesk_answers_are_left_alone(text):
    assert redact(text) == text


def test_every_occurrence_is_replaced():
    text = "Old: rahul.verma@lumora.example, new: rahul.v@lumora.example"

    assert redact(text) == "Old: <EMAIL_ADDRESS>, new: <EMAIL_ADDRESS>"
