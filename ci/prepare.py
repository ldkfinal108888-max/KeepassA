#!/usr/bin/env python3
"""Prepare a disposable CI checkout. Never commit generated signing files."""
import base64
import hashlib
import json
import os
from pathlib import Path
import re
import secrets
import subprocess
from urllib.parse import quote
from uuid import UUID

if Path("local.properties").exists():
    raise SystemExit("Use a clean checkout. Refusing to overwrite local.properties.")
os.umask(0o077)
key = Path(os.environ["RUNNER_TEMP"]) / "keepassa-ci.p12"
data = os.getenv("ANDROID_KEYSTORE_B64")
password = os.getenv("ANDROID_KEYSTORE_PASSWORD")
alias = "keepassa"
if data or password:
    if not (data and password):
        raise SystemExit("Set both signing secrets or neither.")
    key.write_bytes(base64.b64decode(data))
else:
    print("::warning::Temporary signing key. This APK is for testing only.")
    password = secrets.token_hex(24)
    os.environ["ANDROID_KEYSTORE_PASSWORD"] = password
    subprocess.run(["keytool", "-genkeypair", "-storetype", "PKCS12",
                    "-keystore", str(key), "-storepass:env", "ANDROID_KEYSTORE_PASSWORD",
                    "-alias", alias, "-keyalg", "RSA", "-keysize", "3072",
                    "-validity", "3650", "-dname", "CN=KeepassA Fork Test"], check=True)
cert = subprocess.check_output(["keytool", "-exportcert", "-keystore", str(key),
                                "-alias", alias, "-storepass:env", "ANDROID_KEYSTORE_PASSWORD"])
signature = base64.b64encode(hashlib.sha1(cert).digest()).decode()
package = "com.lyy.keepassa.fork"
redirect = f"msauth://{package}/{quote(signature, safe='')}"
print("Android package:", package, "\nMSAL signature hash:", signature, "\nRedirect URI:", redirect)
client_id = os.getenv("MSAL_CLIENT_ID")
if not client_id:
    print("::warning::Register this fork in Microsoft Entra and set MSAL_CLIENT_ID for OneDrive.")
for path in Path("app/src/main/res/raw").glob("auth_config_single_account_*.json"):
    config = json.loads(path.read_text())
    if client_id:
        config["client_id"] = str(UUID(client_id))
    config["redirect_uri"] = redirect
    path.write_text(json.dumps(config, indent=2) + "\n")

def prop(value):
    return value.encode("unicode_escape").decode().replace(" ", "\\ ")

Path("local.properties").write_text(
    f"storeFile={key}\nstorePassword={prop(password)}\nkeyAlias={alias}\n"
    f"keyPassword={prop(password)}\nmsalKey={signature}\n"
)

# Only the CI copy changes. Keep upstream signing and Firebase settings for local builds.
app = Path("app/build.gradle")
gradle = app.read_text()
gradle = gradle.replace('applicationId "com.lyy.keepassa"', f'applicationId "{package}"')
gradle = gradle.replace('"msal_package_name", "com.lyy.keepassa"', f'"msal_package_name", "{package}"')
gradle = re.sub(r"(?m)^  id 'com.google.(?:gms.google-services|firebase.crashlytics)'$", "", gradle)
gradle = re.sub(r"    firebaseCrashlytics \{[^}]*}", "", gradle)
gradle = re.sub(r"(?m)^  implementation .*libs.google.firebase.*$", "", gradle)
gradle = gradle.replace("minifyEnabled true", "minifyEnabled false").replace("shrinkResources true", "shrinkResources false")
# Maven Central's last public version of the four vendor libraries.
gradle = gradle.replace(":0.4.3'", ":0.4.0'")
app.write_text(gradle)
for name in ("service/feat/XLogFeature.kt", "view/main/MainModule.kt"):
    path = Path("app/src/main/java/com/lyy/keepassa") / name
    source = re.sub(r"(?m)^import com\.google\.firebase\..*\n", "", path.read_text())
    path.write_text(source.replace("Firebase.crashlytics.log(message)", ""))
strings = Path("app/src/main/res/values/strings.xml")
strings.write_text(strings.read_text().replace(">KeepassA</string>", ">KeepassA Fork</string>"))
native = Path("thrid/EasyProtector/build.gradle")
native.write_text(native.read_text().replace("android {", "android {\n    ndkVersion '21.4.7075529'", 1))

# The public 0.4.0 AARs use legacy resource namespaces and progress widget paths.
main = Path("app/src/main")
for ext in ("*.kt", "*.java", "*.xml"):
    for path in main.rglob(ext):
        original = path.read_text()
        source = (original.replace("com.lyy.icon.R", "com.example.keepassicon.R")
                  .replace("com.lyy.widget.R", "com.example.uiwidget.R"))
        if source != original:
            path.write_text(source)

# 0.4.0 exposes protected binding. Provide an internal getter on the three owners.
view = main / "java/com/lyy/keepassa/view"
for directory, owner, handlers in [
    ("create/entry", "CreateEntryActivity", "*Handler.kt"),
    ("detail", "EntryDetailActivityNew", "EntryDetailModule.kt"),
    ("dialog/otp/modify", "ModifyOtpDialog", "*Handler.kt"),
]:
    path = view / directory / (owner + ".kt")
    source = re.sub(r"(class " + owner + r" : Base(?:Activity|Dialog)<\w+>\(\) \{)",
                    r"\1\n  internal val handlerBinding get() = binding", path.read_text())
    path.write_text(source)
    for handler in (view / directory).glob(handlers):
        source = re.sub(r"\b(context|ac)\.binding\b", r"\1.handlerBinding", handler.read_text())
        handler.write_text(source)

# Data Binding treats the uppercase package ProgressBar as a class. Keep a lowercase bridge.
bridge = main / "java/com/lyy/keepassa/widget/pb/RoundProgressBarWidthNumber.kt"
bridge.parent.mkdir(parents=True, exist_ok=True)
bridge.write_text("""package com.lyy.keepassa.widget.pb

import android.content.Context
import android.util.AttributeSet

class RoundProgressBarWidthNumber(context: Context, attrs: AttributeSet?) :
    com.lyy.keepassa.widget.ProgressBar.RoundProgressBarWidthNumber(context, attrs)
""")

# Resolve plugins directly. Avoid trying every third-party repository for metadata.
root = Path("build.gradle")
source = root.read_text().replace("classpath libs.google.firebase.gradle", "")
source = source.replace("id 'com.google.gms.google-services' version '4.4.3' apply false", "")
root.write_text(source)
settings = Path("settings.gradle")
source = settings.read_text()
plugins, dependencies = source.split("dependencyResolutionManagement {", 1)
plugins = """pluginManagement {
  repositories {
    google { content { includeGroupByRegex 'com[.]android.*'; includeGroupByRegex 'androidx[.].*'; includeGroup 'com.google.testing.platform' } }
    mavenCentral()
    gradlePluginPortal()
  }
}

"""
dependencies = dependencies.replace("mavenLocal()", "")
dependencies = dependencies.replace("maven { url 'https://maven.aliyun.com/nexus/content/groups/public/' }",
    """maven {
      url 'https://maven.aliyun.com/nexus/content/groups/public/'
      content {
        includeGroup 'com.gyf.immersionbar'
        includeGroup 'com.tencent.mars'
        includeGroup 'com.ypx.yimagepicker'
        includeGroup 'com.zzhoujay.markdown'
        includeGroup 'com.zzhoujay.richtext'
        includeGroup 'me.jessyan'
      }
    }""")
dependencies = dependencies.replace("maven { url 'https://jitpack.io' }",
    "maven { url 'https://jitpack.io'; content { includeGroup 'com.github.jadepeakpoet.ARouter' } }")
dependencies = dependencies.replace("Duo-SDK-Feed/maven/v1'",
    "Duo-SDK-Feed/maven/v1'\n      content { includeGroup 'com.microsoft.device.display' }")
# Shared runners occasionally receive HTTP 429 from Maven Central.
# Prefer Google's Central mirror and retain Central for artifacts missing there.
repositories = plugins + "dependencyResolutionManagement {" + dependencies
settings.write_text(repositories.replace("    mavenCentral()",
    "    maven { url 'https://maven-central.storage-download.googleapis.com/maven2/' }\n    mavenCentral()"))
catalog = Path("libs.versions.toml")
catalog.write_text(catalog.read_text().replace('microsoft-msal = "2.+"', 'microsoft-msal = "2.2.3"'))
