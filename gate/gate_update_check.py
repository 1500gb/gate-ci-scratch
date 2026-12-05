"""Windows gate: prove the update verification path with the shipped payload.

Run with the app's own interpreter:
  payload\\runtime\\python.exe gate_update_check.py <app_root> <path_to_exe>

<app_root> is the folder holding payload\\ ; <path_to_exe> is ShadoTech-1.9.55.exe.
Creates a throwaway test keypair here and prints PASS/FAIL lines. Nothing is
written outside a temp file, nothing is published, no network is used.
"""
import base64, hashlib, json, os, sys, tempfile

def main():
    root = sys.argv[1] if len(sys.argv) > 1 else '.'
    exe = sys.argv[2] if len(sys.argv) > 2 else ''
    sys.path.insert(0, os.path.join(root, 'payload', 'extensions'))
    import update_check as uc
    from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey
    from cryptography.hazmat.primitives import serialization

    ok = []
    def line(tag, detail):
        ok.append(tag)
        print('%-4s %s' % (tag, detail))

    print('interpreter:', sys.version.split()[0])
    print('embedded key:', uc.EMBEDDED_PUBLIC_KEY_B64)
    line('PASS' if uc.EMBEDDED_PUBLIC_KEY_B64 == 'GCTzIHwZdgmeirfUBagCfQHH4h4yNGfXmIQNgxXGVJ0=' else 'FAIL',
         'embedded public key is the owner key')

    raw = open(exe, 'rb').read() if exe and os.path.isfile(exe) else b''
    man = {'version': '1.9.55', 'min_version': '1.9.16',
           'released_at': '2026-12-07T10:00:00Z',
           'url': 'https://github.com/1500gb/shado-tech/releases/latest/download/ShadoTech-1.9.55.exe',
           'size_bytes': len(raw), 'sha256': hashlib.sha256(raw).hexdigest(),
           'notes_ar': 'اختبار', 'notes_en': 'test'}
    mb = json.dumps(man, ensure_ascii=False, indent=2).encode()

    sk = Ed25519PrivateKey.generate()
    pub = base64.b64encode(sk.public_key().public_bytes(
        serialization.Encoding.Raw, serialization.PublicFormat.Raw)).decode()
    sig = sk.sign(mb)
    minisig = 'untrusted comment: gate test\n' + base64.b64encode(b'Ed' + b'\x00' * 8 + sig).decode() + '\n'

    d = uc.check_for_update(mb, minisig, '1.9.50', pub)
    line('PASS' if d.status == 'available' else 'FAIL', 'test-keypair manifest accepted: %s' % d.status)

    try:
        uc.check_for_update(mb, minisig, '1.9.50')
        line('FAIL', 'embedded owner key ACCEPTED a foreign signature')
    except uc.VerificationError as e:
        line('PASS', 'embedded owner key refused the foreign signature: %s' % e)

    bad = bytearray(mb); bad[bad.index(b'1.9.55')] = ord('9')
    try:
        uc.check_for_update(bytes(bad), minisig, '1.9.50', pub)
        line('FAIL', 'tampered manifest ACCEPTED')
    except uc.VerificationError as e:
        line('PASS', 'tampered manifest refused: %s' % e)

    if raw:
        m = uc.parse_manifest(mb)
        try:
            uc.verify_installer_after_download(exe, m)
            line('PASS', 'installer size and sha256 match the manifest (%d bytes, %s)' % (len(raw), m.sha256[:16]))
        except uc.VerificationError as e:
            line('FAIL', 'installer check refused the real EXE: %s' % e)
        wrong = uc.Manifest(version=m.version, version_text=m.version_text, min_version=m.min_version,
                            released_at=m.released_at, url=m.url, size_bytes=m.size_bytes,
                            sha256='0' * 64, notes_ar=m.notes_ar, notes_en=m.notes_en)
        try:
            uc.verify_installer_after_download(exe, wrong)
            line('FAIL', 'installer with a wrong sha256 ACCEPTED')
        except uc.VerificationError as e:
            line('PASS', 'installer with a wrong sha256 refused: %s' % e)
    else:
        line('FAIL', 'no EXE given, installer checks skipped')

    print('---')
    print('RESULT: %d PASS, %d FAIL' % (ok.count('PASS'), ok.count('FAIL')))
    return 0 if ok.count('FAIL') == 0 else 1

if __name__ == '__main__':
    sys.exit(main())
