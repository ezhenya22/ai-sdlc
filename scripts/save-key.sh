#!/bin/sh
# Saves a secret from the macOS clipboard into .env (gitignored, mode 600). Never prints the secret.
# Usage: copy the secret, then run one of:
#   sh scripts/save-key.sh            Anthropic API key        (sk-ant-…)  -> ANTHROPIC_API_KEY
#   sh scripts/save-key.sh supabase   Supabase access token    (sbp_…)     -> SUPABASE_ACCESS_TOKEN
#   sh scripts/save-key.sh testdb     test project's database password      -> SUPABASE_TEST_DB_PASSWORD
#   sh scripts/save-key.sh testkey    test project's publishable key (sb_publishable_…) -> SUPABASE_TEST_PUBLISHABLE_KEY
cd "$(dirname "$0")/.." || exit 1
case "${1:-anthropic}" in
  anthropic) var=ANTHROPIC_API_KEY;    prefix='sk-ant-'; label='an Anthropic key';;
  supabase)  var=SUPABASE_ACCESS_TOKEN; prefix='sbp_';    label='a Supabase access token';;
  testdb)    var=SUPABASE_TEST_DB_PASSWORD; prefix='';   label="the test project's database password";;
  testkey)   var=SUPABASE_TEST_PUBLISHABLE_KEY; prefix='sb_publishable_'; label="the test project's publishable key";;
  *) echo "Unknown kind '$1'. Use: anthropic | supabase | testdb | testkey"; exit 1;;
esac
k="$(pbpaste | tr -d '[:space:]')"
case "$k" in
  "$prefix"*) ;;
  *) echo "The clipboard doesn't hold $label (it should start with $prefix). Copy it and run this again."; exit 1;;
esac
[ ${#k} -ge 16 ] || { echo "That looks too short. Copy the whole value and run this again."; exit 1; }
umask 077
grep -v "^$var=" .env 2>/dev/null > .env.tmp || true
printf '%s=%s\n' "$var" "$k" >> .env.tmp && mv .env.tmp .env && chmod 600 .env
printf '' | pbcopy
echo "saved $var (starts with ${k%"${k#??????}"}…, ${#k} characters). Clipboard cleared."
