#!/bin/bash
# 构建原生 iOS IPA（Objective-C + SpriteKit 游戏，非 WebView）
# 用法: build_native_ipa.sh <GameName> <m源文件> <bundleId> <显示名>
# 产出: /data/ios-build/out-native/<GameName>.ipa（arm64 Mach-O，ldid 签名）
set -euo pipefail

GAME="$1"; SRC="$2"; BID="$3"; LABEL="$4"
ROOT=/data/ios-build
SDK="$ROOT/sdks/iPhoneOS16.5.sdk"
LDOID="$ROOT/tp-ldid/ldid"
TARGET="arm64-apple-ios13.0"
OUT="$ROOT/out-native"; mkdir -p "$OUT"

[ -f "$SRC" ] || { echo "找不到源文件: $SRC"; exit 1; }
[ -f "$SDK/SDKSettings.plist" ] || { echo "找不到 SDK"; exit 1; }

WORK=$(mktemp -d); trap 'rm -rf "$WORK"' EXIT
APP="$WORK/$GAME.app"
mkdir -p "$APP"

echo "[1/4] clang 交叉编译原生 SpriteKit 游戏 (arm64) ..."
clang -target "$TARGET" -isysroot "$SDK" -fobjc-arc -Wall -fuse-ld=lld \
  -framework UIKit -framework SpriteKit -framework Foundation -framework CoreGraphics \
  -o "$APP/$GAME" "$SRC"

echo "[2/4] 生成 Info.plist + ldid 签名 ..."
sed -e "s/__GAME__/$GAME/g" -e "s/__BID__/$BID/g" -e "s/__LABEL__/$LABEL/g" \
    "$ROOT/ios-wrapper/Info.plist" > "$APP/Info.plist"
"$LDOID" -S "$APP/$GAME"

echo "[3/4] 打包 .ipa (Payload/$GAME.app) ..."
mkdir -p "$WORK/Payload"
cp -R "$APP" "$WORK/Payload/"
( cd "$WORK" && zip -qry "$OUT/$GAME.ipa" Payload )

echo "[4/4] 验证 ..."
echo "  可执行文件: $(file "$APP/$GAME" | grep -oE 'Mach-O[^,]*arm64[^,]*' | head -1)"
echo "  签名: $("$LDOID" -d "$APP/$GAME" 2>/dev/null | head -1)"
echo "  IPA: $OUT/$GAME.ipa ($(du -h "$OUT/$GAME.ipa" | cut -f1))"
echo "  IPA 内容:"; unzip -l "$OUT/$GAME.ipa" | sed 's/^/    /' | head -10