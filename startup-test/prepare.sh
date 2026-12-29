#!/bin/bash
# Makes a throw-away certificate and lets the DEBUG build of the app in <app dir> trust it. Release builds are never touched.
set -euo pipefail
app=$1; certs=$2
mkdir -p "$certs"
if [ ! -f "$certs/cert.pem" ]; then
  openssl req -x509 -newkey rsa:2048 -nodes -days 2 -subj /CN=mock-ha -addext "subjectAltName=IP:10.0.2.2,IP:127.0.0.1" \
    -keyout "$certs/key.pem" -out "$certs/cert.pem" 2>/dev/null
fi
d=$app/src/debug
mkdir -p "$d/res/raw" "$d/res/xml"
cp "$certs/cert.pem" "$d/res/raw/mock_ha.pem"
cat > "$d/res/xml/mock_trust.xml" <<X
<network-security-config><base-config cleartextTrafficPermitted="true"><trust-anchors>
<certificates src="system"/><certificates src="@raw/mock_ha"/></trust-anchors></base-config></network-security-config>
X
cat > "$d/AndroidManifest.xml" <<X
<manifest xmlns:android="http://schemas.android.com/apk/res/android"><application android:networkSecurityConfig="@xml/mock_trust"/></manifest>
X
