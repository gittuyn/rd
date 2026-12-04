"""Verify an APK's v2/v3 signature block without the Android SDK.

Parses the APK Signing Block, checks every signer's signature over the
signed-data blob and recomputes the chunked content digest, so a build can be
checked on a machine that only has Python and the JDK.
"""

import hashlib
import struct
import sys

from cryptography import x509
from cryptography.hazmat.primitives import hashes
from cryptography.hazmat.primitives.asymmetric import padding

V2_BLOCK_ID = 0x7109871A
V3_BLOCK_ID = 0xF05368C0

ALGORITHMS = {
    0x0101: ("RSASSA-PSS-SHA256", "pss", hashes.SHA256()),
    0x0102: ("RSASSA-PSS-SHA512", "pss", hashes.SHA512()),
    0x0103: ("RSASSA-PKCS1-SHA256", "pkcs1", hashes.SHA256()),
    0x0104: ("RSASSA-PKCS1-SHA512", "pkcs1", hashes.SHA512()),
}


def u32(buf, off):
    return struct.unpack("<I", buf[off:off + 4])[0]


def u64(buf, off):
    return struct.unpack("<Q", buf[off:off + 8])[0]


def length_prefixed(buf, off):
    size = u32(buf, off)
    return buf[off + 4:off + 4 + size], off + 4 + size


def sequence(buf):
    """Split a length-prefixed sequence into its length-prefixed elements."""
    items = []
    off = 0
    while off < len(buf):
        item, off = length_prefixed(buf, off)
        items.append(item)
    return items


CHUNK_SIZE = 1048576


def chunked_digest(sections, algorithm):
    """Digest of the ZIP sections as specified by APK signature scheme v2.

    All three sections are chunked as one stream: the chunk count in the
    top-level header is the total across sections, not per section.
    """
    name = algorithm.name
    chunk_digests = []
    for section in sections:
        chunks = [
            section[i:i + CHUNK_SIZE]
            for i in range(0, len(section), CHUNK_SIZE)
        ] or [b""]
        chunk_digests.extend(
            hashlib.new(name, b"\xa5" + struct.pack("<I", len(chunk)) + chunk).digest()
            for chunk in chunks
        )
    header = b"\x5a" + struct.pack("<I", len(chunk_digests))
    return hashlib.new(name, header + b"".join(chunk_digests)).digest()


def signing_block(apk):
    eocd = apk.rfind(b"PK\x05\x06")
    if eocd < 0:
        raise SystemExit("not a zip: no end-of-central-directory record")
    cd_size = u32(apk, eocd + 12)
    cd_offset = u32(apk, eocd + 16)
    if apk[cd_offset - 16:cd_offset] != b"APK Sig Block 42":
        return None, cd_offset, cd_size, eocd
    block_size = u64(apk, cd_offset - 24)
    start = cd_offset - 8 - block_size
    block = apk[start:cd_offset - 8]
    pairs = {}
    off = 8
    while off < len(block) - 24:
        pair_size = u64(block, off)
        pair_id = u32(block, off + 8)
        pairs[pair_id] = block[off + 12:off + 8 + pair_size]
        off += 8 + pair_size
    return (start, pairs), cd_offset, cd_size, eocd


def check_signer(signer, scheme):
    signed_data, off = length_prefixed(signer, 0)
    if scheme == 3:
        # v3 keeps two bare uint32 SDK bounds between the signed data and the
        # signatures, so they cannot be split with length prefixes.
        off += 8
    signatures, off = length_prefixed(signer, off)
    public_key, off = length_prefixed(signer, off)
    signed_fields = sequence(signed_data)
    digests_blob, certs_blob = signed_fields[0], signed_fields[1]

    certificates = [
        x509.load_der_x509_certificate(der) for der in sequence(certs_blob)
    ]
    key = certificates[0].public_key()

    verdicts = []
    for record in sequence(signatures):
        algorithm = u32(record, 0)
        signature, _ = length_prefixed(record, 4)
        name, mode, digest = ALGORITHMS.get(algorithm, (hex(algorithm), None, None))
        if mode is None:
            verdicts.append((name, "UNKNOWN_ALGORITHM"))
            continue
        try:
            if mode == "pss":
                key.verify(
                    signature,
                    signed_data,
                    padding.PSS(mgf=padding.MGF1(digest), salt_length=digest.digest_size),
                    digest,
                )
            else:
                key.verify(signature, signed_data, padding.PKCS1v15(), digest)
            verdicts.append((name, "VALID"))
        except Exception as exc:  # noqa: BLE001 - the reason is what we report
            verdicts.append((name, f"INVALID ({type(exc).__name__})"))

    content_digests = {}
    for record in sequence(digests_blob):
        algorithm = u32(record, 0)
        value, _ = length_prefixed(record, 4)
        content_digests[algorithm] = value

    return certificates, verdicts, content_digests, key


def verify(path):
    apk = open(path, "rb").read()
    located, cd_offset, cd_size, eocd = signing_block(apk)
    report = {"file": path, "size": len(apk)}

    if located is None:
        report["signed"] = False
        report["reason"] = "no APK signing block (v1 only or unsigned)"
        return report
    start, pairs = located
    report["signed"] = True
    report["signing_block_ids"] = [hex(pair_id) for pair_id in pairs]
    report["v1_signed"] = b"META-INF/MANIFEST.MF" in apk

    contents = apk[:start]
    central_directory = apk[cd_offset:cd_offset + cd_size]
    eocd_bytes = bytearray(apk[eocd:])
    struct.pack_into("<I", eocd_bytes, 16, start)

    def content_digest(algorithm):
        return chunked_digest(
            (contents, central_directory, bytes(eocd_bytes)), algorithm
        )

    for scheme, block_id in ((2, V2_BLOCK_ID), (3, V3_BLOCK_ID)):
        blob = pairs.get(block_id)
        if blob is None:
            continue
        signers = sequence(blob)[0]
        for index, signer in enumerate(sequence(signers)):
            certs, verdicts, digests, key = check_signer(signer, scheme)
            entry = {
                "scheme": f"v{scheme}",
                "signer": index,
                "subject": certs[0].subject.rfc4514_string(),
                "cert_sha256": ":".join(f"{b:02X}" for b in certs[0].fingerprint(hashes.SHA256())),
                "cert_chain_length": len(certs),
                "self_signed": certs[0].issuer == certs[0].subject,
                "not_after": str(certs[0].not_valid_after_utc.date()),
                "key": f"{type(key).__name__} {getattr(key, 'key_size', '')}".strip(),
                "signatures": verdicts,
            }
            checked = []
            for algorithm_id, (name, _, digest) in ALGORITHMS.items():
                stored = digests.get(algorithm_id)
                if stored is None or digest is None:
                    continue
                checked.append((name, stored == content_digest(digest)))
            entry["content_digests"] = checked
            report.setdefault("signers", []).append(entry)
    return report


def main(argv):
    failures = 0
    for path in argv:
        report = verify(path)
        print(f"== {report['file']}  ({report['size']:,} bytes)")
        if not report["signed"]:
            print(f"   NOT SIGNED: {report['reason']}")
            failures += 1
            continue
        print(f"   signing block: {', '.join(report['signing_block_ids'])}")
        print(f"   v1 (JAR) signature: {'present' if report['v1_signed'] else 'absent'}")
        for signer in report.get("signers", []):
            print(f"   {signer['scheme']} signer {signer['signer']}: {signer['subject']}")
            print(f"      cert sha256 : {signer['cert_sha256']}")
            print(f"      chain       : {signer['cert_chain_length']} cert(s), "
                  f"self-signed={signer['self_signed']}, expires {signer['not_after']}")
            print(f"      key         : {signer['key']}")
            for name, verdict in signer["signatures"]:
                print(f"      signature   : {name} -> {verdict}")
                if verdict != "VALID":
                    failures += 1
            for name, matched in signer["content_digests"]:
                print(f"      digest      : {name} matches={matched}")
                if not matched:
                    failures += 1
    return 1 if failures else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
