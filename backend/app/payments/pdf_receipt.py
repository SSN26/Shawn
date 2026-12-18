"""Pure-Python valid PDF 1.4 receipt generator for Shawn ($hawn) transactions."""

from __future__ import annotations


def _pdf_escape(text: str) -> str:
    return text.replace("\\", "\\\\").replace("(", "\\(").replace(")", "\\)")


def generate_receipt_pdf(
    *,
    receipt_number: str,
    transaction_reference: str,
    provider_reference: str,
    institution_name: str,
    category: str,
    account_reference: str,
    amount: str,
    platform_fee: str,
    total_payable: str,
    currency: str,
    issued_at: str,
    verification_hash: str,
    utility_token: str | None = None,
) -> bytes:
    """Build a single-page valid PDF 1.4 receipt without external binary dependencies."""
    lines: list[tuple[int, int, int, str]] = [
        (50, 770, 20, "$hawn - Official Payment Receipt"),
        (50, 748, 10, "Smart Payments Platform | Verified Settlement Record"),
        (50, 725, 11, "-" * 72),
        (50, 700, 12, f"Receipt Number:        {receipt_number}"),
        (50, 680, 12, f"Transaction Reference: {transaction_reference}"),
        (50, 660, 12, f"Provider Reference:    {provider_reference}"),
        (50, 640, 12, f"Recipient Institution: {institution_name}"),
        (50, 620, 12, f"Category:              {category.replace('_', ' ').title()}"),
        (50, 600, 12, f"Account / Reference:   {account_reference}"),
        (50, 575, 11, "-" * 72),
        (50, 552, 12, f"Bill Amount:           {amount} {currency}"),
        (50, 532, 12, f"Platform Fee:          {platform_fee} {currency}"),
        (50, 510, 14, f"Total Paid:            {total_payable} {currency}"),
    ]

    next_y = 482
    if utility_token:
        lines.append((50, next_y, 13, f"ZESA Prepaid Token:    {utility_token}"))
        next_y -= 28

    lines.extend(
        [
            (50, next_y, 11, "-" * 72),
            (50, next_y - 22, 10, f"Issued At (UTC):       {issued_at}"),
            (50, next_y - 40, 9, f"Verification SHA-256:  {verification_hash}"),
            (50, next_y - 68, 9, "Authorized via explicit PIN/MFA verification. Retain for your financial records."),
        ]
    )

    stream_cmds = ["BT"]
    for x, y, size, text in lines:
        stream_cmds.append(f"/F1 {size} Tf")
        stream_cmds.append(f"1 0 0 1 {x} {y} Tm")
        stream_cmds.append(f"({_pdf_escape(text)}) Tj")
    stream_cmds.append("ET")
    stream_bytes = "\n".join(stream_cmds).encode("latin-1", errors="replace")

    objects: list[bytes] = [
        b"1 0 obj\n<< /Type /Catalog /Pages 2 0 R >>\nendobj\n",
        b"2 0 obj\n<< /Type /Pages /Kids [3 0 R] /Count 1 >>\nendobj\n",
        b"3 0 obj\n<< /Type /Page /Parent 2 0 R /MediaBox [0 0 612 792] /Contents 4 0 R /Resources << /Font << /F1 5 0 R >> >> >>\nendobj\n",
        f"4 0 obj\n<< /Length {len(stream_bytes)} >>\nstream\n".encode("ascii")
        + stream_bytes
        + b"\nendstream\nendobj\n",
        b"5 0 obj\n<< /Type /Font /Subtype /Type1 /BaseFont /Helvetica >>\nendobj\n",
    ]

    buf = bytearray(b"%PDF-1.4\n")
    offsets: list[int] = [0]
    for obj in objects:
        offsets.append(len(buf))
        buf.extend(obj)

    xref_pos = len(buf)
    buf.extend(f"xref\n0 {len(objects) + 1}\n".encode("ascii"))
    buf.extend(b"0000000000 65535 f \n")
    for off in offsets[1:]:
        buf.extend(f"{off:010d} 00000 n \n".encode("ascii"))

    buf.extend(
        (
            f"trailer\n<< /Size {len(objects) + 1} /Root 1 0 R >>\n"
            f"startxref\n{xref_pos}\n%%EOF\n"
        ).encode("ascii")
    )
    return bytes(buf)
