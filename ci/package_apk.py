#!/usr/bin/env python3
"""Check the APK's MSAL config, then sign with the matching key if provided."""
import base64
import hashlib
import json
import os
from pathlib import Path
import shutil
import subprocess
from tempfile import TemporaryDirectory
from urllib.parse import unquote
import zipfile

tools = Path(os.environ["ANDROID_HOME"]) / "build-tools/34.0.0"
apk, = Path("app/build/outputs/apk/dev/release").glob("*-unsigned.apk")
out = Path("dist")
out.mkdir(exist_ok=True)
config = json.loads(Path("app/src/main/res/raw/auth_config_single_account_release.json").read_text())
package = "io.github.ldkfinal108888max.kpa"
signature = unquote(config["redirect_uri"].removeprefix(f"msauth://{package}/"))
manifest = subprocess.check_output([tools / "aapt", "dump", "xmltree", apk, "AndroidManifest.xml"], text=True)
if f'"{package}"' not in manifest or f'"/{signature}"' not in manifest:
    raise SystemExit("MSAL callback does not match AndroidManifest.xml")
with zipfile.ZipFile(apk) as archive:
    # AGP can shorten resource names, so identify MSAL JSON by content.
    matches = 0
    for entry in archive.infolist():
        if not entry.filename.startswith("res/") or entry.file_size > 65536:
            continue
        body = archive.read(entry)
        if b'"redirect_uri"' in body and body.lstrip().startswith(b"{"):
            data = json.loads(body)
            if any(data[field] != config[field] for field in ("client_id", "redirect_uri")):
                raise SystemExit("Unexpected Microsoft identity configuration in APK")
            matches += 1
    if not matches:
        raise SystemExit("No MSAL configuration in APK")

encoded = os.environ.pop("ANDROID_KEYSTORE_B64", "").strip()
password = os.getenv("ANDROID_KEYSTORE_PASSWORD")
if bool(encoded) != bool(password):
    raise SystemExit("Both signing secrets are required. Check the repository's Actions secrets.")
if encoded:
    with TemporaryDirectory() as temp:
        key = Path(temp) / "key.p12"
        key.write_bytes(base64.b64decode("".join(encoded.split()), validate=True))
        cert = subprocess.check_output(["keytool", "-exportcert", "-keystore", key,
                                       "-alias", "keepassa", "-storepass:env", "ANDROID_KEYSTORE_PASSWORD"])
        if base64.b64encode(hashlib.sha1(cert).digest()).decode() != signature:
            raise SystemExit("Signing certificate does not match the Android registration.")
        target = out / "KeepassA-fork-arm64.apk"
        subprocess.run([tools / "apksigner", "sign", "--ks", key, "--ks-key-alias", "keepassa",
                        "--ks-pass", "env:ANDROID_KEYSTORE_PASSWORD", "--v4-signing-enabled", "false",
                        "--out", target, apk], check=True)
    subprocess.run([tools / "apksigner", "verify", "--verbose", "--print-certs", target], check=True)
else:
    print("::warning::No signing secrets. This unsigned APK requires offline signing before installation.")
    target = out / "KeepassA-fork-arm64-unsigned.apk"
    shutil.copyfile(apk, target)
subprocess.run([tools / "zipalign", "-c", "4", target], check=True)
checksum = hashlib.sha256(target.read_bytes()).hexdigest() + "  " + target.name
print(checksum)
(out / "SHA256SUMS").write_text(checksum + "\n")
if os.getenv("GITHUB_OUTPUT"):
    with open(os.environ["GITHUB_OUTPUT"], "a") as output:
        print("kind=" + ("signed" if encoded else "unsigned"), file=output)
