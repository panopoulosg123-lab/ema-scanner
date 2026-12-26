"""Public release and stable strategy identifiers used for delivery history."""
RELEASE = '4.2.0'
VERSION = 'elliott-ema-macd-v' + RELEASE
LEGACY_VERSION = 'elliott-ema-macd-v3.0.0'
READABLE_VERSIONS = {VERSION, LEGACY_VERSION, 'elliott-ema-macd-v4.1.0', 'elliott-ema-macd-v4.0.0'}
# Preserve acknowledged v2 delivery keys. Side is already part of each key.
ELLIOTT_ID = 'elliott-ema-macd-v1'
HOOK_ID = 'macd-hook-12-26-9-slow-v1'
